import 'package:mathtricks_app/features/auth/domain/auth_user.dart';

/// Auth operations the presentation layer depends on (D-042).
abstract interface class AuthRepository {
  /// POST /auth/login — persists the token pair on success.
  Future<AuthSession> login({
    required String email,
    required String password,
  });

  /// POST /auth/register — server sends the verification email;
  /// returns the server message (no tokens issued here).
  Future<String> register({
    required String email,
    required String password,
    required String displayName,
  });

  /// GET /auth/me with the stored access token; `null` when no
  /// usable session survives (tokens cleared).
  Future<AuthUser?> restoreSession();

  /// POST /auth/logout (public endpoint) then clears local tokens.
  Future<void> logout();
}
