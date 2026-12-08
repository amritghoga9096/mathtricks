import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';

/// Maps Dio failures to [AppException] using the backend envelope
/// `{error: {code, message, details}}` (shared by all repositories).
AppException mapApiError(DioException error) {
  final status = error.response?.statusCode;
  final body = error.response?.data;
  if (body is Map<String, dynamic>) {
    final envelope = body['error'];
    if (envelope is Map<String, dynamic>) {
      return AppException(
        envelope['code'] as String? ?? 'error',
        envelope['message'] as String? ?? 'Request failed',
        statusCode: status,
        details: envelope['details'],
      );
    }
  }
  if (status == null) {
    return const AppException(
      'network',
      'Cannot reach the server. Check your connection.',
    );
  }
  return AppException('http_$status', 'Request failed', statusCode: status);
}
