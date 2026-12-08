import 'package:dio/dio.dart';
import 'package:memora/core/network/token_storage.dart';

/// Builds the shared Dio HTTP client with auth header injection and
/// safe timeouts (PRD §11.4). Never logs request/response bodies.
Dio createApiClient({
  required String baseUrl,
  required TokenStorage tokenStorage,
  VoidCallback? onUnauthorized,
}) {
  final dio = Dio(
    BaseOptions(
      baseUrl: baseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 30),
      sendTimeout: const Duration(seconds: 30),
      headers: const {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
      },
    ),
  );

  dio.interceptors.add(
    _AuthInterceptor(
      tokenStorage: tokenStorage,
      onUnauthorized: onUnauthorized,
    ),
  );
  dio.interceptors.add(_IdempotentGetRetryInterceptor(dio));
  return dio;
}

typedef VoidCallback = void Function();

class _AuthInterceptor extends Interceptor {
  new({required this.tokenStorage, this.onUnauthorized});

  final TokenStorage tokenStorage;
  final VoidCallback? onUnauthorized;

  @override
  Future<void> onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    final token = await tokenStorage.readAccessToken();
    if (token != null && token.isNotEmpty) {
      options.headers['Authorization'] = 'Bearer $token';
    }
    handler.next(options);
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler handler) {
    if (err.response?.statusCode == 401) {
      onUnauthorized?.call();
    }
    handler.next(err);
  }
}

/// Retries idempotent GET requests once on transient network errors (PRD §11.4).
class _IdempotentGetRetryInterceptor extends Interceptor {
  new(this._dio);
  final Dio _dio;

  @override
  Future<void> onError(DioException err, ErrorInterceptorHandler handler) async {
    final isGet = err.requestOptions.method.toUpperCase() == 'GET';
    final alreadyRetried = err.requestOptions.extra['retried'] == true;
    final isNetworkError = err.type == DioExceptionType.connectionError ||
        err.type == DioExceptionType.connectionTimeout;

    if (isGet && !alreadyRetried && isNetworkError) {
      final retryOptions = err.requestOptions
        ..extra = {...err.requestOptions.extra, 'retried': true};
      try {
        final response = await _dio.fetch<Object?>(retryOptions);
        handler.resolve(response);
        return;
      } on DioException catch (retryErr) {
        handler.next(retryErr);
        return;
      }
    }
    handler.next(err);
  }
}
