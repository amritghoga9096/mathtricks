import 'package:mathtricks_app/features/auth/domain/auth_user.dart';
import 'package:mathtricks_app/features/auth/domain/organization.dart';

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

  /// POST /auth/password/forgot — backend mails a reset link (Phase 16).
  /// Returns the server message, which is deliberately generic so the
  /// screen cannot be used to discover which emails have accounts.
  Future<String> requestPasswordReset({required String email});

  /// POST /auth/verify-email — consumes a token from a verification link.
  Future<String> verifyEmail({required String token});

  /// POST /auth/resend-verification — generic response either way.
  Future<String> resendVerification({required String email});

  // --- tenants (Phase 17, D-076) ------------------------------------------

  /// GET /orgs — every organization this account belongs to.
  Future<List<OrganizationMembership>> myOrganizations();

  /// Which tenant the device is currently acting in (null = platform view).
  Future<String?> readActiveOrganization();

  /// Switches the tenant for all future requests.
  Future<void> selectOrganization(String? organizationId);
}
