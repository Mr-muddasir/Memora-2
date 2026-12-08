import 'package:memora/core/routing/app_router.dart';

/// Authenticated user profile returned by login, register, and `GET /api/v1/profile`.
///
/// Holds identity, role (which controls which screens/routes the user sees),
/// and optional timestamp of when LLM consent was recorded.
class UserProfile {
  const new({
    required this.userId,
    required this.name,
    required this.email,
    required this.role,
    this.llmConsentAt,
  });

  factory fromJson(Map<String, Object?> json) {
    return UserProfile(
      userId: json['user_id']! as String,
      name: json['name']! as String,
      email: json['email']! as String,
      role: _parseRole(json['role']! as String),
      llmConsentAt: json['llm_consent_at'] != null
          ? DateTime.parse(json['llm_consent_at']! as String)
          : null,
    );
  }

  final String userId;
  final String name;
  final String email;
  final UserRole role;
  final DateTime? llmConsentAt;

  static UserRole _parseRole(String raw) => switch (raw) {
        'doctor' => UserRole.doctor,
        'caretaker' => UserRole.caretaker,
        _ => UserRole.patient,
      };
}

/// Access and refresh JWT pair issued on login or token refresh.
class AuthTokenPair {
  const new({
    required this.accessToken,
    required this.refreshToken,
    required this.expiresIn,
  });

  factory fromJson(Map<String, Object?> json) {
    return AuthTokenPair(
      accessToken: json['access_token']! as String,
      refreshToken: json['refresh_token']! as String,
      expiresIn: (json['expires_in']! as num).toInt(),
    );
  }

  final String accessToken;
  final String refreshToken;
  final int expiresIn;
}

/// Result of updating profile fields, indicating whether an email change awaits verification.
class ProfileUpdateResult {
  const new({required this.profile, required this.emailChangePending});

  final UserProfile profile;
  final bool emailChangePending;
}

/// Abstract repository contract for authentication, email verification,
/// password reset, and profile management.
abstract interface class AuthRepository {
  Future<UserProfile> register({
    required String name,
    required String email,
    required String password,
    required UserRole role,
    required bool privacyNoticeAccepted,
  });

  Future<String> resendVerification({required String email});

  Future<UserProfile> login({required String email, required String password});

  Future<void> logout();

  Future<String> requestPasswordReset({required String email});

  Future<UserProfile> getProfile();

  Future<ProfileUpdateResult> updateProfile({String? name, String? email});

  Future<void> deleteAccount();
}
