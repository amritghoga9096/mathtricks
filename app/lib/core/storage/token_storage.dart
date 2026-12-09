import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Access/refresh token wrapper — platform keystore/keychain only,
/// never SQLite (OFFLINE_SYNC_DESIGN §2).
class TokenStorage {
  TokenStorage({FlutterSecureStorage? storage})
      : _storage = storage ?? const FlutterSecureStorage();

  final FlutterSecureStorage _storage;

  static const _accessKey = 'auth_access_token';
  static const _refreshKey = 'auth_refresh_token';
  static const _orgKey = 'active_organization_id';

  Future<String?> readAccess() => _storage.read(key: _accessKey);
  Future<String?> readRefresh() => _storage.read(key: _refreshKey);

  /// Tenant this device is acting in (Phase 17, D-076). Null = platform.
  ///
  /// It lives beside the tokens because it is scoped to the session: on
  /// logout, or when the refresh token dies, the choice is cleared with them
  /// rather than lingering into whoever signs in next on this device.
  Future<String?> readActiveOrg() => _storage.read(key: _orgKey);

  Future<void> saveActiveOrg(String? organizationId) async {
    if (organizationId == null || organizationId.isEmpty) {
      await _storage.delete(key: _orgKey);
    } else {
      await _storage.write(key: _orgKey, value: organizationId);
    }
  }

  Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    await _storage.write(key: _accessKey, value: accessToken);
    await _storage.write(key: _refreshKey, value: refreshToken);
  }

  Future<void> clear() async {
    await _storage.delete(key: _accessKey);
    await _storage.delete(key: _refreshKey);
    await _storage.delete(key: _orgKey);
  }
}
