/// Authenticated user — mirrors backend `UserOut` (Phase 4).
class AuthUser {
  const AuthUser({
    required this.id,
    required this.email,
    required this.displayName,
    required this.emailVerified,
    required this.mfaEnabled,
    this.organizationId,
  });

  final String id;
  final String email;
  final String displayName;
  final bool emailVerified;
  final bool mfaEnabled;

  /// Tenant this session acts in (Phase 17, D-071). Null = platform content.
  final String? organizationId;

  factory AuthUser.fromJson(Map<String, dynamic> json) {
    return AuthUser(
      id: json['id'] as String,
      email: json['email'] as String,
      displayName: json['display_name'] as String? ?? '',
      emailVerified: json['email_verified'] as bool? ?? false,
      mfaEnabled: json['mfa_enabled'] as bool? ?? false,
      organizationId: json['organization_id'] as String?,
    );
  }
}

/// Token pair + user as returned by login/refresh (TokenOut + user).
class AuthSession {
  const AuthSession({
    required this.accessToken,
    required this.refreshToken,
    required this.user,
  });

  final String accessToken;
  final String refreshToken;
  final AuthUser user;
}
