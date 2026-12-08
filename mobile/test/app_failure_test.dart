import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:memora/core/errors/app_failure.dart';

DioException _makeError({
  DioExceptionType type = DioExceptionType.badResponse,
  int statusCode = 500,
  Object? data,
}) {
  final req = RequestOptions(path: '/api/v1/test');
  return DioException(
    requestOptions: req,
    type: type,
    response: data == null ? null : Response<Object?>(requestOptions: req, statusCode: statusCode, data: data),
  );
}

void main() {
  group('mapDioException', () {
    test('maps connection and timeout errors to OfflineFailure', () {
      for (final type in [
        DioExceptionType.connectionError,
        DioExceptionType.connectionTimeout,
        DioExceptionType.receiveTimeout,
      ]) {
        expect(mapDioException(_makeError(type: type)), isA<OfflineFailure>());
      }
    });

    test('maps standard backend error envelope codes', () {
      final cases = <(String, Type)>[
        ('UNAUTHENTICATED', UnauthenticatedFailure),
        ('EMAIL_NOT_VERIFIED', EmailNotVerifiedFailure),
        ('ACCESS_DENIED', AccessDeniedFailure),
        ('NOT_FOUND', NotFoundFailure),
        ('CONFLICT', ConflictFailure),
        ('RATE_LIMITED', RateLimitedFailure),
        ('INTERNAL', ServerFailure),
      ];

      for (final (code, expectedType) in cases) {
        final failure = mapDioException(
          _makeError(
            statusCode: 400,
            data: {
              'error': {'code': code, 'message': 'Plain message'},
            },
          ),
        );
        expect(failure.runtimeType, expectedType);
        expect(failure.message, 'Plain message');
      }
    });

    test('maps validation details into fieldErrors map', () {
      final failure = mapDioException(
        _makeError(
          statusCode: 422,
          data: {
            'error': {
              'code': 'VALIDATION_ERROR',
              'message': 'Invalid input',
              'details': [
                {'field': 'email', 'issue': 'must be valid'},
              ],
            },
          },
        ),
      );
      expect(failure, isA<ValidationFailure>());
      expect((failure as ValidationFailure).fieldErrors['email'], 'must be valid');
    });
  });
}
