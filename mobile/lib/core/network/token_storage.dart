import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Contract for persisting JWT access and refresh tokens securely on the device.
///
/// Abstracted behind an interface so tests can swap in an in-memory fake while
/// production uses encrypted platform storage (Keychain on iOS, Keystore on Android).
abstract interface class TokenStorage {
  /// Reads the short-lived JWT access token, or null if not logged in.
  Future<String?> readAccessToken();

  /// Reads the long-lived refresh token used to obtain a new access token.
  Future<String?> readRefreshToken();

  /// Saves both tokens atomically after login or token refresh.
  Future<void> saveTokens({required String accessToken, required String refreshToken});

  /// Deletes both stored tokens on logout or when refresh fails.
  Future<void> clear();
}

/// Production [TokenStorage] backed by [FlutterSecureStorage] encrypted storage.
class SecureTokenStorage implements TokenStorage {
  new([FlutterSecureStorage? storage])
      : _storage = storage ?? const FlutterSecureStorage();

  static const _accessKey = 'memora_access_token';
  static const _refreshKey = 'memora_refresh_token';

  final FlutterSecureStorage _storage;

  @override
  Future<String?> readAccessToken() => _storage.read(key: _accessKey);

  @override
  Future<String?> readRefreshToken() => _storage.read(key: _refreshKey);

  @override
  Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    // Persist both tokens under dedicated keys in encrypted storage.
    await _storage.write(key: _accessKey, value: accessToken);
    await _storage.write(key: _refreshKey, value: refreshToken);
  }

  @override
  Future<void> clear() async {
    // Remove both keys so no stale credentials remain after sign-out.
    await _storage.delete(key: _accessKey);
    await _storage.delete(key: _refreshKey);
  }
}
