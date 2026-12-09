import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/constants/api_paths.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';

/// Bearer attachment + transparent refresh (D-039, Phase 11).
///
/// Flow on 401 (original request only):
///   1. single-flight refresh — concurrent 401s share one POST
///      /auth/refresh (never stampede the endpoint);
///   2. on success: store the new pair, retry the original request
///      exactly once (`extra['retried']`);
///   3. on failure: clear tokens and notify [onUnauthorized].
///
/// The refresh call uses a bare Dio without this interceptor, so a
/// 401 from /auth/refresh itself cannot recurse.
class AuthInterceptor extends Interceptor {
  AuthInterceptor({
    required this.storage,
    required String baseUrl,
    this.onUnauthorized,
  }) : _refreshDio = Dio(BaseOptions(baseUrl: baseUrl));

  final TokenStorage storage;
  final void Function()? onUnauthorized;
  final Dio _refreshDio;

  static const _header = 'Authorization';
  static const _orgHeader = 'X-Organization-Id';
  static const _retriedKey = 'auth_retried';

  Future<_TokenPair>? _inFlightRefresh;

  @override
  void onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    final token = await storage.readAccess();
    if (token != null && token.isNotEmpty) {
      options.headers[_header] = 'Bearer $token';
    }
    // Tenant the user is acting in (Phase 17, D-076). Sent on every request
    // so the server scopes content, the leaderboard and permissions to it;
    // absent means the platform view, which is the narrower one.
    final org = await storage.readActiveOrg();
    if (org != null && org.isNotEmpty) {
      options.headers[_orgHeader] = org;
    }
    handler.next(options);
  }

  @override
  Future<void> onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    final options = err.requestOptions;
    final unauthorized = err.response?.statusCode == 401;
    final alreadyRetried = options.extra[_retriedKey] == true;
    final isRefreshCall = options.path == ApiPaths.refresh;

    if (!unauthorized || alreadyRetried || isRefreshCall) {
      handler.next(err);
      return;
    }

    try {
      final tokens = await _refreshTokens();
      options.headers[_header] = 'Bearer ${tokens.access}';
      options.extra[_retriedKey] = true;
      final response = await _refreshDio.fetch<dynamic>(options);
      handler.resolve(response);
    } catch (_) {
      await storage.clear();
      onUnauthorized?.call();
      handler.next(err);
    }
  }

  /// Single-flight refresh: one shared future while in progress.
  Future<_TokenPair> _refreshTokens() {
    return _inFlightRefresh ??= _doRefresh().whenComplete(() {
      _inFlightRefresh = null;
    });
  }

  Future<_TokenPair> _doRefresh() async {
    final refresh = await storage.readRefresh();
    if (refresh == null || refresh.isEmpty) {
      throw StateError('no refresh token');
    }
    try {
      final response = await _refreshDio.post<dynamic>(
        ApiPaths.refresh,
        data: {'refresh_token': refresh},
      );
      final data = response.data;
      if (data is! Map<String, dynamic>) {
        throw StateError('unexpected refresh response');
      }
      final pair = _TokenPair(
        access: data['access_token'] as String,
        refresh: data['refresh_token'] as String,
      );
      await storage.saveTokens(
        accessToken: pair.access,
        refreshToken: pair.refresh,
      );
      return pair;
    } catch (error) {
      if (error is StateError) rethrow;
      throw StateError('refresh failed');
    }
  }
}

class _TokenPair {
  const _TokenPair({required this.access, required this.refresh});

  final String access;
  final String refresh;
}
