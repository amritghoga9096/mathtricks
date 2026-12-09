import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/constants/api_paths.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/features/auth/domain/auth_repository.dart';
import 'package:mathtricks_app/features/auth/domain/auth_user.dart';
import 'package:mathtricks_app/features/auth/domain/organization.dart';

/// Dio-backed auth repository against the Phase 4 contracts.
class AuthRepositoryImpl implements AuthRepository {
  AuthRepositoryImpl({required this.api, required this.storage});

  final ApiClient api;
  final TokenStorage storage;

  @override
  Future<AuthSession> login({
    required String email,
    required String password,
  }) async {
    final data = await _post(
      ApiPaths.login,
      {'email': email, 'password': password},
    );
    final session = _sessionFrom(data);
    await storage.saveTokens(
      accessToken: session.accessToken,
      refreshToken: session.refreshToken,
    );
    return session;
  }

  @override
  Future<String> register({
    required String email,
    required String password,
    required String displayName,
  }) async {
    final data = await _post(
      ApiPaths.register,
      {'email': email, 'password': password, 'display_name': displayName},
    );
    return data['message'] as String? ?? 'Registration successful.';
  }

  @override
  Future<AuthUser?> restoreSession() async {
    final access = await storage.readAccess();
    if (access == null || access.isEmpty) return null;
    try {
      final response = await api.dio.get<dynamic>(ApiPaths.me);
      final data = response.data;
      if (data is! Map<String, dynamic>) return null;
      return AuthUser.fromJson(data);
    } on DioException catch (error) {
      final status = error.response?.statusCode;
      if (status == 401 || status == 403) {
        // interceptor already attempted a transparent refresh
        await storage.clear();
        return null;
      }
      rethrow; // offline / server down — caller decides (offline-first)
    }
  }

  @override
  Future<void> logout() async {
    final refresh = await storage.readRefresh();
    try {
      if (refresh != null && refresh.isNotEmpty) {
        await api.dio.post<dynamic>(
          ApiPaths.logout,
          data: {'refresh_token': refresh},
        );
      }
    } on DioException {
      // best-effort server logout — local logout must still happen
    } finally {
      await storage.clear();
    }
  }

  @override
  Future<String> requestPasswordReset({required String email}) async {
    final data = await _post(ApiPaths.forgotPassword, {'email': email});
    return data['message'] as String? ??
        'If the account exists, a reset email was sent.';
  }

  @override
  Future<String> verifyEmail({required String token}) async {
    final data = await _post(ApiPaths.verifyEmail, {'token': token});
    return data['message'] as String? ?? 'Email verified successfully';
  }

  @override
  Future<String> resendVerification({required String email}) async {
    final data = await _post(ApiPaths.resendVerification, {'email': email});
    return data['message'] as String? ??
        'If the account exists, a verification email was sent';
  }

  // --- tenants (Phase 17, D-076) -----------------------------------------

  @override
  Future<List<OrganizationMembership>> myOrganizations() async {
    final data = await _get(ApiPaths.organizations);
    final rows = data['organizations'];
    if (rows is! List) return const [];
    return rows
        .whereType<Map<String, dynamic>>()
        .map(OrganizationMembership.fromJson)
        .toList();
  }

  @override
  Future<String?> readActiveOrganization() => storage.readActiveOrg();

  @override
  Future<void> selectOrganization(String? organizationId) =>
      storage.saveActiveOrg(organizationId);

  // --- helpers -----------------------------------------------------------

  Future<Map<String, dynamic>> _get(String path) async {
    try {
      final response = await api.dio.get<dynamic>(path);
      final data = response.data;
      if (data is! Map<String, dynamic>) {
        throw const AppException('invalid_response', 'Unexpected response');
      }
      return data;
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  Future<Map<String, dynamic>> _post(
    String path,
    Map<String, dynamic> body,
  ) async {
    try {
      final response = await api.dio.post<dynamic>(path, data: body);
      final data = response.data;
      if (data is! Map<String, dynamic>) {
        throw const AppException('invalid_response', 'Unexpected response');
      }
      return data;
    } on DioException catch (error) {
      throw _mapError(error);
    }
  }

  AuthSession _sessionFrom(Map<String, dynamic> data) {
    return AuthSession(
      accessToken: data['access_token'] as String,
      refreshToken: data['refresh_token'] as String,
      user: AuthUser.fromJson(
        data['user'] as Map<String, dynamic>? ?? const {},
      ),
    );
  }

  /// Backend error envelope: {error: {code, message, ...}}.
  AppException _mapError(DioException error) {
    final status = error.response?.statusCode;
    final body = error.response?.data;
    if (body is Map<String, dynamic>) {
      final envelope = body['error'];
      if (envelope is Map<String, dynamic>) {
        return AppException(
          envelope['code'] as String? ?? 'error',
          envelope['message'] as String? ?? 'Request failed',
          statusCode: status,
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
}
