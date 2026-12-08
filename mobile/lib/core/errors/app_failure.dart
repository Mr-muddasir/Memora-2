import 'package:dio/dio.dart';

/// Sealed failure hierarchy used across repositories and controllers.
///
/// Repositories catch [DioException] and convert it into one of these typed
/// failures so UI screens always show a safe, plain-English message instead of
/// raw HTTP codes or stack traces.
sealed class AppFailure implements Exception {
  const new(this.message);
  final String message;
}

/// Raised when the device has no network connectivity or a request times out.
final class OfflineFailure extends AppFailure {
  const new()
      : super('No internet connection. Please connect and try again.');
}

/// Raised when the user's access/refresh session is missing or has expired.
final class UnauthenticatedFailure extends AppFailure {
  const new([
    super.message = 'Your session has ended. Please log in again.',
  ]);
}

/// Raised when login is blocked because the user has not verified their email yet.
final class EmailNotVerifiedFailure extends AppFailure {
  const new([
    super.message = 'Please verify your email address before logging in.',
  ]);
}

/// Raised when the signed-in user lacks permission for a requested resource (HTTP 403).
final class AccessDeniedFailure extends AppFailure {
  const new([
    super.message = 'You do not have access to this information.',
  ]);
}

/// Raised when a requested record (memory, link, user) does not exist (HTTP 404).
final class NotFoundFailure extends AppFailure {
  const new([
    super.message = 'The requested information was not found.',
  ]);
}

/// Raised on invalid user input (HTTP 422), optionally carrying per-field errors.
final class ValidationFailure extends AppFailure {
  const new(super.message, {this.fieldErrors = const {}});
  final Map<String, String> fieldErrors;
}

/// Raised when an action conflicts with existing server state (e.g. duplicate email, HTTP 409).
final class ConflictFailure extends AppFailure {
  const new(super.message);
}

/// Raised when the backend rate-limits repeated requests (HTTP 429).
final class RateLimitedFailure extends AppFailure {
  const new([
    super.message = 'Too many requests. Please wait a moment and try again.',
  ]);
}

/// Fallback failure for unexpected 5xx server errors or unparseable responses.
final class ServerFailure extends AppFailure {
  const new([
    super.message = 'Something went wrong. Please try again.',
  ]);
}

/// Translates any [DioException] from the HTTP layer into a typed [AppFailure].
///
/// Checks connection/timeout types first, then inspects the backend's
/// `{ "error": { "code": ..., "message": ..., "details": [...] } }` envelope.
AppFailure mapDioException(DioException error) {
  // Network/timeout errors have no HTTP response body, so map directly to OfflineFailure.
  if (error.type == DioExceptionType.connectionError ||
      error.type == DioExceptionType.connectionTimeout ||
      error.type == DioExceptionType.receiveTimeout ||
      error.type == DioExceptionType.sendTimeout) {
    return const OfflineFailure();
  }

  // Parse the standardized backend error envelope `{ error: { code, message, details } }`.
  final data = error.response?.data;
  if (data is Map<String, Object?>) {
    final err = data['error'];
    if (err is Map<String, Object?>) {
      final code = err['code'] as String?;
      final message =
          (err['message'] as String?) ?? 'Something went wrong. Please try again.';
      return switch (code) {
        'UNAUTHENTICATED' => UnauthenticatedFailure(message),
        'EMAIL_NOT_VERIFIED' => EmailNotVerifiedFailure(message),
        'ACCESS_DENIED' => AccessDeniedFailure(message),
        'NOT_FOUND' => NotFoundFailure(message),
        'VALIDATION_ERROR' => ValidationFailure(
            message,
            fieldErrors: _parseDetails(err['details']),
          ),
        'CONFLICT' => ConflictFailure(message),
        'RATE_LIMITED' => RateLimitedFailure(message),
        _ => ServerFailure(message),
      };
    }
  }
  return const ServerFailure();
}

/// Extracts `{field: issue}` pairs from the backend `details` validation array.
Map<String, String> _parseDetails(Object? raw) {
  if (raw is! List<Object?>) return const {};
  final result = <String, String>{};
  for (final item in raw) {
    if (item is Map<String, Object?>) {
      final field = item['field'];
      final issue = item['issue'];
      if (field is String && issue is String) {
        result[field] = issue;
      }
    }
  }
  return result;
}
