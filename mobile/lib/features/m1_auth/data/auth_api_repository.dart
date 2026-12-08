import 'package:dio/dio.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/network/token_storage.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/features/m1_auth/domain/auth_models.dart';

/// Dio implementation of [AuthRepository] talking to `/api/v1`.
class AuthApiRepository implements AuthRepository {
  const new({required this._dio, required this._tokenStorage});

  final Dio _dio;
  final TokenStorage _tokenStorage;

  @override
  Future<UserProfile> register({
    required String name,
    required String email,
    required String password,
    required UserRole role,
    required bool privacyNoticeAccepted,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, Object?>>(
        '/api/v1/auth/register',
        data: {
          'name': name.trim(),
          'email': email.trim(),
          'password': password,
          'role': role.name,
          'privacy_notice_accepted': privacyNoticeAccepted,
        },
      );
      return UserProfile.fromJson(res.data!);
    });
  }

  @override
  Future<String> resendVerification({required String email}) {
    return _guard(() async {
      final res = await _dio.post<Map<String, Object?>>(
        '/api/v1/auth/resend-verification',
        data: {'email': email.trim()},
      );
      return (res.data?['message'] as String?) ?? 'Verification email sent.';
    });
  }

  @override
  Future<UserProfile> login({
    required String email,
    required String password,
  }) {
    return _guard(() async {
      final res = await _dio.post<Map<String, Object?>>(
        '/api/v1/auth/login',
        data: {'email': email.trim(), 'password': password},
      );
      final body = res.data!;
      final tokens = AuthTokenPair.fromJson(body['tokens']! as Map<String, Object?>);
      await _tokenStorage.saveTokens(
        accessToken: tokens.accessToken,
        refreshToken: tokens.refreshToken,
      );
      return UserProfile.fromJson(body['profile']! as Map<String, Object?>);
    });
  }

  @override
  Future<void> logout() async {
    try {
      await _dio.post<Object?>('/api/v1/auth/logout');
    } on DioException {
      // Always clear local tokens even if network logout fails (FR-M1-12).
    } finally {
      await _tokenStorage.clear();
    }
  }

  @override
  Future<String> requestPasswordReset({required String email}) {
    return _guard(() async {
      final res = await _dio.post<Map<String, Object?>>(
        '/api/v1/auth/password-reset',
        data: {'email': email.trim()},
      );
      return (res.data?['message'] as String?) ??
          'If an account with this email address exists, a password reset link was sent.';
    });
  }

  @override
  Future<UserProfile> getProfile() {
    return _guard(() async {
      final res = await _dio.get<Map<String, Object?>>('/api/v1/profile');
      return UserProfile.fromJson(res.data!);
    });
  }

  @override
  Future<ProfileUpdateResult> updateProfile({String? name, String? email}) {
    return _guard(() async {
      final payload = <String, Object?>{};
      if (name != null) payload['name'] = name.trim();
      if (email != null) payload['email'] = email.trim();
      final res = await _dio.patch<Map<String, Object?>>(
        '/api/v1/profile',
        data: payload,
      );
      final body = res.data!;
      return ProfileUpdateResult(
        profile: UserProfile.fromJson(body['profile']! as Map<String, Object?>),
        emailChangePending: (body['email_change_pending'] as bool?) ?? false,
      );
    });
  }

  @override
  Future<void> deleteAccount() async {
    await _guard(() async {
      await _dio.delete<Object?>(
        '/api/v1/account',
        data: {'confirm': true},
      );
      await _tokenStorage.clear();
    });
  }

  /// Executes a Dio call and translates any [DioException] into a safe [AppFailure].
  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on DioException catch (err) {
      throw mapDioException(err);
    }
  }
}
