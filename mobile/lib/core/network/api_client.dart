import 'dart:async';

import 'package:dio/dio.dart';
import 'package:memora/core/network/token_storage.dart';

/// Builds the shared Dio HTTP client used by every API repository.
///
/// Configures base timeouts (10s connect, 30s send/receive), JSON headers,
/// automatic Bearer token injection, single-flight 401 token refresh, and
/// one-time retry for failed idempotent GET requests. Request/response bodies
/// are never logged to avoid leaking sensitive health or auth data.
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

  // Order matters: attach auth & handle 401 refresh first, then retry transient GET failures.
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

/// Interceptor that injects `Authorization: Bearer <token>` on outgoing requests
/// and transparently refreshes an expired access token when the server returns 401.
class _AuthAndRefreshInterceptor extends Interceptor {
  new({
    required this.dio,
    required this.tokenStorage,
    this.onUnauthorized,
  });

  final Dio dio;
  final TokenStorage tokenStorage;
  final VoidCallback? onUnauthorized;
  // Shared Completer so multiple simultaneous 401s wait on ONE refresh request.
  Completer<bool>? _refreshInFlight;

  @override
  Future<void> onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    // Public endpoints (login, register, refresh) pass `skipAuth: true` to omit the header.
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

    // When a protected endpoint returns 401, attempt a single token refresh and replay
    // the original request once. Skip if this request already retried or is login/refresh.
    if (status == 401 && !alreadyRefreshed && !isAuthEndpoint) {
      final refreshed = await _tryRefreshSingleFlight();
      if (refreshed) {
        // Mark `refreshed: true` so a second 401 won't trigger an infinite refresh loop.
        final retryOpts = err.requestOptions
          ..extra = {...err.requestOptions.extra, 'refreshed': true};
        try {
          // Replay the original request; onRequest will inject the newly saved access token.
          final res = await dio.fetch<Object?>(retryOpts);
          handler.resolve(res);
          return;
        } on DioException catch (retryErr) {
          handler.next(retryErr);
          return;
        }
      }
      // Refresh failed or no refresh token existed -> notify AuthController to log out.
      onUnauthorized?.call();
    }
    handler.next(err);
  }

  /// Coalesces concurrent 401 refresh attempts into a single `/api/v1/auth/refresh` call.
  ///
  /// Returns `true` if new tokens were saved, or `false` if refresh failed (clearing tokens).
  Future<bool> _tryRefreshSingleFlight() async {
    // If another request already started a refresh, await its result instead of calling /refresh again.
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
      // Call refresh with `skipAuth: true` so the expired access token is not attached.
      final res = await dio.post<Map<String, Object?>>(
        '/api/v1/auth/refresh',
        data: {'refresh_token': refresh},
        options: Options(extra: const {'skipAuth': true}),
      );
      final body = res.data;
      final access = body?['access_token'] as String?;
      final nextRefresh = body?['refresh_token'] as String?;
      if (access != null && nextRefresh != null) {
        // Save rotated access + refresh tokens for subsequent requests.
        await tokenStorage.saveTokens(accessToken: access, refreshToken: nextRefresh);
        completer.complete(true);
        return true;
      }
      completer.complete(false);
      return false;
    } on DioException {
      // Refresh token is invalid/expired; wipe stored tokens so user must log in again.
      await tokenStorage.clear();
      completer.complete(false);
      return false;
    } finally {
      _refreshInFlight = null;
    }
  }
}

/// Retries idempotent GET requests once when they fail due to a transient connection error or timeout.
class _IdempotentGetRetryInterceptor extends Interceptor {
  new(this._dio);
  final Dio _dio;

  @override
  Future<void> onError(DioException err, ErrorInterceptorHandler handler) async {
    final isGet = err.requestOptions.method.toUpperCase() == 'GET';
    final alreadyRetried = err.requestOptions.extra['retried'] == true;
    final isNetworkError = err.type == DioExceptionType.connectionError ||
        err.type == DioExceptionType.connectionTimeout;

    // Only retry GETs (safe/idempotent) once so we never duplicate POST/PATCH/DELETE mutations.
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
