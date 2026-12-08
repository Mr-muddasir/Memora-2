import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/network/api_client.dart';
import 'package:memora/core/network/token_storage.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/features/m1_auth/data/auth_api_repository.dart';
import 'package:memora/features/m1_auth/domain/auth_models.dart';

// Override at build/run time with `--dart-define=MEMORA_API_URL=...` (e.g. for physical devices).
const String _envApiBaseUrl = String.fromEnvironment('MEMORA_API_URL');

/// Resolves the backend API base URL from `--dart-define=MEMORA_API_URL` or platform defaults.
String get apiBaseUrl {
  if (_envApiBaseUrl.isNotEmpty) return _envApiBaseUrl;
  // Android emulator maps 10.0.2.2 to the host machine's localhost.
  return kIsWeb ? 'http://127.0.0.1:8000' : 'http://10.0.2.2:8000';
}

/// Riverpod provider for encrypted token storage.
final tokenStorageProvider = Provider<TokenStorage>((ref) => SecureTokenStorage());

/// Riverpod provider for the shared authenticated Dio client.
final Provider<Dio> apiClientProvider = Provider<Dio>((ref) {
  return createApiClient(
    baseUrl: apiBaseUrl,
    tokenStorage: ref.watch(tokenStorageProvider),
    onUnauthorized: () => ref.read(authControllerProvider.notifier).handleSessionExpired(),
  );
});

/// Riverpod provider for [AuthRepository].
final authRepositoryProvider = Provider<AuthRepository>((ref) {
  return AuthApiRepository(
    dio: ref.watch(apiClientProvider),
    tokenStorage: ref.watch(tokenStorageProvider),
  );
});

/// Immutable UI state for authentication, current profile, and pending feedback.
///
/// - [session]: drives GoRouter redirects (`UnauthenticatedSession`, `UnverifiedSession`, or `AuthenticatedSession`).
/// - [profile]: full user details once signed in.
/// - [busy]: true while a network request is in flight (disables submit buttons).
/// - [error] / [infoMessage]: plain-English feedback shown in a `NoticeBanner`.
class AuthState {
  const new({
    this.session = const UnauthenticatedSession(),
    this.profile,
    this.busy = false,
    this.error,
    this.infoMessage,
  });

  final AuthSession session;
  final UserProfile? profile;
  final bool busy;
  final AppFailure? error;
  final String? infoMessage;

  AuthState copyWith({
    AuthSession? session,
    UserProfile? profile,
    bool? busy,
    AppFailure? error,
    String? infoMessage,
    bool clearError = false,
    bool clearInfo = false,
    bool clearProfile = false,
  }) {
    return AuthState(
      session: session ?? this.session,
      profile: clearProfile ? null : (profile ?? this.profile),
      busy: busy ?? this.busy,
      error: clearError ? null : (error ?? this.error),
      infoMessage: clearInfo ? null : (infoMessage ?? this.infoMessage),
    );
  }
}

/// Riverpod controller managing login, registration, profile updates, and logout.
final authControllerProvider = NotifierProvider<AuthController, AuthState>(AuthController.new);

/// Listenable bridge so `go_router` reacts immediately to auth session changes.
final sessionListenableProvider = Provider<ValueNotifier<AuthSession>>((ref) {
  final notifier = ValueNotifier<AuthSession>(ref.read(authControllerProvider).session);
  ref
    ..listen<AuthState>(authControllerProvider, (_, next) {
      notifier.value = next.session;
    })
    ..onDispose(notifier.dispose);
  return notifier;
});

/// Notifier driving auth state transitions and keeping [AuthSession] in sync with the router.
class AuthController extends Notifier<AuthState> {
  @override
  AuthState build() => const AuthState();

  AuthRepository get _repo => ref.read(authRepositoryProvider);

  /// Signs in with email/password and stores tokens; routes unverified accounts to [UnverifiedSession].
  Future<bool> login({required String email, required String password}) async {
    state = state.copyWith(busy: true, clearError: true, clearInfo: true);
    try {
      final profile = await _repo.login(email: email, password: password);
      state = AuthState(
        session: AuthenticatedSession(
          userId: profile.userId,
          role: profile.role,
          name: profile.name,
        ),
        profile: profile,
      );
      return true;
    } on EmailNotVerifiedFailure catch (failure) {
      state = AuthState(
        session: UnverifiedSession(email: email.trim()),
        error: failure,
      );
      return false;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return false;
    }
  }

  /// Registers a new account and moves to [UnverifiedSession] until email verification completes.
  Future<bool> register({
    required String name,
    required String email,
    required String password,
    required UserRole role,
    required bool privacyNoticeAccepted,
  }) async {
    state = state.copyWith(busy: true, clearError: true, clearInfo: true);
    try {
      await _repo.register(
        name: name,
        email: email,
        password: password,
        role: role,
        privacyNoticeAccepted: privacyNoticeAccepted,
      );
      state = AuthState(
        session: UnverifiedSession(email: email.trim()),
        infoMessage: 'We sent a verification link to ${email.trim()}.',
      );
      return true;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return false;
    }
  }

  /// Requests a new email verification link for an unverified account.
  Future<void> resendVerification(String email) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      final msg = await _repo.resendVerification(email: email);
      state = state.copyWith(busy: false, infoMessage: msg);
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
    }
  }

  /// Sends a password-reset email request for the given address.
  Future<void> requestPasswordReset(String email) async {
    state = state.copyWith(busy: true, clearError: true, clearInfo: true);
    try {
      final msg = await _repo.requestPasswordReset(email: email);
      state = state.copyWith(busy: false, infoMessage: msg);
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
    }
  }

  /// Updates the user's name or email and refreshes the active session.
  Future<bool> updateProfile({String? name, String? email}) async {
    state = state.copyWith(busy: true, clearError: true, clearInfo: true);
    try {
      final result = await _repo.updateProfile(name: name, email: email);
      final p = result.profile;
      state = state.copyWith(
        busy: false,
        profile: p,
        session: AuthenticatedSession(userId: p.userId, role: p.role, name: p.name),
        infoMessage: result.emailChangePending
            ? 'Profile saved. Check your new email address to verify the change.'
            : 'Profile saved.',
      );
      return true;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return false;
    }
  }

  /// Signs out on the server (best-effort) and clears local tokens.
  Future<void> logout() async {
    state = state.copyWith(busy: true, clearError: true, clearInfo: true);
    await _repo.logout();
    state = const AuthState();
  }

  /// Permanently deletes the user's account and resets local auth state.
  Future<bool> deleteAccount() async {
    state = state.copyWith(busy: true, clearError: true, clearInfo: true);
    try {
      await _repo.deleteAccount();
      state = const AuthState();
      return true;
    } on AppFailure catch (failure) {
      state = state.copyWith(busy: false, error: failure);
      return false;
    }
  }

  /// Clears any unverified/error state and returns the router to `/login`.
  void returnToLogin() {
    state = const AuthState();
  }

  /// Resets an active session back to unauthenticated when token refresh fails.
  void handleSessionExpired() {
    if (state.session is AuthenticatedSession) {
      state = const AuthState(error: UnauthenticatedFailure());
    }
  }
}
