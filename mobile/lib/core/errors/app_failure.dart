import 'package:dio/dio.dart';

/// Sealed failure hierarchy at the mobile boundary (PRD §15.1).
/// Every failure carries a plain-English user message, never a raw error code.
sealed class AppFailure implements Exception {
  const new(this.message);
  final String message;
}

/// Failure raised when the device cannot reach the server or a request times out.
final class OfflineFailure extends AppFailure {
  const new()
      : super('No internet connection. Please connect and try again.');
}

/// Failure raised when the user's access/refresh session is missing or expired.
final class UnauthenticatedFailure extends AppFailure {
  const new([
    super.message = 'Your session has ended. Please log in again.',
  ]);
}

/// Failure raised when login is blocked because the email address is not yet verified.
final class EmailNotVerifiedFailure extends AppFailure {
  const new([
    super.message = 'Please verify your email address before logging in.',
  ]);
}

/// Failure raised when the authenticated user lacks permission for a resource.
final class AccessDeniedFailure extends AppFailure {
  const new([
    super.message = 'You do not have access to this information.',
  ]);
}

/// Failure raised when a requested record does not exist on the server.
final class NotFoundFailure extends AppFailure {
  const new([
    super.message = 'The requested information was not found.',
  ]);
}

/// Failure raised on invalid input, optionally carrying per-field validation messages.
final class ValidationFailure extends AppFailure {
  const new(super.message, {this.fieldErrors = const {}});
  final Map<String, String> fieldErrors;
}

/// Failure raised when an operation conflicts with existing server state (e.g. duplicate email).
final class ConflictFailure extends AppFailure {
  const new(super.message);
}

/// Failure raised when the backend rate-limits repeated requests.
final class RateLimitedFailure extends AppFailure {
  const new([
    super.message = 'Too many requests. Please wait a moment and try again.',
  ]);
}

/// Fallback failure for unexpected 5xx or unparsed server responses.
final class ServerFailure extends AppFailure {
  const new([
    super.message = 'Something went wrong. Please try again.',
  ]);
}

/// Maps any [DioException] into a safe [AppFailure].
AppFailure mapDioException(DioException error) {
  if (error.type == DioExceptionType.connectionError ||
      error.type == DioExceptionType.connectionTimeout ||
      error.type == DioExceptionType.receiveTimeout ||
      error.type == DioExceptionType.sendTimeout) {
    return const OfflineFailure();
  }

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
