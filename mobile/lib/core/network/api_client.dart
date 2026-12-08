import 'dart:async';

import 'package:dio/dio.dart';
import 'package:memora/core/network/token_storage.dart';

/// Builds the shared Dio HTTP client with auth header injection, single-in-flight
/// token refresh, and safe timeouts (PRD §11.4). Never logs request/response bodies.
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

  dio.interceptors
    ..add(
      _AuthAndRefreshInterceptor(
        dio: dio,
        tokenStorage: tokenStorage,
        onUnauthorized: onUnauthorized,
      ),
    )
    ..add(_IdempotentGetRetryInterceptor(dio));
  return dio;
}

typedef VoidCallback = void Function();

/// Attaches Bearer tokens to outgoing requests and refreshes expired access tokens once on 401.
class _AuthAndRefreshInterceptor extends Interceptor {
  new({
    required this.dio,
    required this.tokenStorage,
    this.onUnauthorized,
  });

  final Dio dio;
  final TokenStorage tokenStorage;
  final VoidCallback? onUnauthorized;
  Completer<bool>? _refreshInFlight;

  @override
  Future<void> onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    if (options.extra['skipAuth'] != true) {
      final token = await tokenStorage.readAccessToken();
      if (token != null && token.isNotEmpty) {
        options.headers['Authorization'] = 'Bearer $token';
      }
    }
    handler.next(options);
  }

  @override
  Future<void> onError(DioException err, ErrorInterceptorHandler handler) async {
    final status = err.response?.statusCode;
    final path = err.requestOptions.path;
    final alreadyRefreshed = err.requestOptions.extra['refreshed'] == true;
    final isAuthEndpoint = path.contains('/auth/login') || path.contains('/auth/refresh');

    // On 401 from a normal endpoint, refresh tokens once and replay the failed request.
    if (status == 401 && !alreadyRefreshed && !isAuthEndpoint) {
      final refreshed = await _tryRefreshSingleFlight();
      if (refreshed) {
        final retryOpts = err.requestOptions
          ..extra = {...err.requestOptions.extra, 'refreshed': true};
        try {
          final res = await dio.fetch<Object?>(retryOpts);
          handler.resolve(res);
          return;
        } on DioException catch (retryErr) {
          handler.next(retryErr);
          return;
        }
      }
      onUnauthorized?.call();
    }
    handler.next(err);
  }

  /// Coalesces concurrent 401 refresh attempts into a single `/auth/refresh` call.
  Future<bool> _tryRefreshSingleFlight() async {
    if (_refreshInFlight != null) {
      return await _refreshInFlight!.future;
    }
    final completer = Completer<bool>();
    _refreshInFlight = completer;
    try {
      final refresh = await tokenStorage.readRefreshToken();
      if (refresh == null || refresh.isEmpty) {
        completer.complete(false);
        return false;
      }
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/auth/refresh',
        data: {'refresh_token': refresh},
        options: Options(extra: const {'skipAuth': true}),
      );
      final body = res.data;
      final access = body?['access_token'] as String?;
      final nextRefresh = body?['refresh_token'] as String?;
      if (access != null && nextRefresh != null) {
        await tokenStorage.saveTokens(accessToken: access, refreshToken: nextRefresh);
        completer.complete(true);
        return true;
      }
      completer.complete(false);
      return false;
    } on DioException {
      await tokenStorage.clear();
      completer.complete(false);
      return false;
    } finally {
      _refreshInFlight = null;
    }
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
