import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/network/auth_interceptor.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';

/// Backend API client (Dio) — base URL comes from
/// `--dart-define=API_BASE_URL` (D-039), never hardcoded per device.
class ApiClient {
  ApiClient({
    required String baseUrl,
    required TokenStorage storage,
    void Function()? onUnauthorized,
  }) : dio = Dio(
          BaseOptions(
            baseUrl: baseUrl,
            connectTimeout: const Duration(seconds: 15),
            receiveTimeout: const Duration(seconds: 30),
            headers: {'Content-Type': 'application/json'},
            responseType: ResponseType.json,
          ),
        ) {
    dio.interceptors.add(
      AuthInterceptor(
        storage: storage,
        baseUrl: baseUrl,
        onUnauthorized: onUnauthorized,
      ),
    );
  }

  final Dio dio;
}
