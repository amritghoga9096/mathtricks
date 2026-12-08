import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/constants/api_paths.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/network/api_error.dart';

/// Transport seam so the engine is unit-testable with a fake (D-047).
abstract interface class SyncTransport {
  /// POST /sync/events — returns the decoded body
  /// {results: [...], server_time, device_id}.
  Future<Map<String, dynamic>> postEvents(
    List<Map<String, dynamic>> events,
    String deviceId,
  );

  /// GET /sync/changes?since=… — full-state snapshot.
  Future<Map<String, dynamic>> getChanges(String? since);
}

class ApiSyncTransport implements SyncTransport {
  ApiSyncTransport({required this.api});

  final ApiClient api;

  @override
  Future<Map<String, dynamic>> postEvents(
    List<Map<String, dynamic>> events,
    String deviceId,
  ) async {
    try {
      final response = await api.dio.post<dynamic>(
        ApiPaths.syncEvents,
        data: {'device_id': deviceId, 'events': events},
      );
      return _map(response.data);
    } on DioException catch (error) {
      throw mapApiError(error); // network → AppException('network')
    }
  }

  @override
  Future<Map<String, dynamic>> getChanges(String? since) async {
    try {
      final response = await api.dio.get<dynamic>(
        ApiPaths.syncChanges,
        queryParameters: since == null ? null : {'since': since},
      );
      return _map(response.data);
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }

  Map<String, dynamic> _map(dynamic data) {
    if (data is! Map<String, dynamic>) {
      throw StateError('unexpected sync response shape');
    }
    return data;
  }
}
