import 'package:mathtricks_app/features/auth/domain/auth_user.dart';
import 'package:mathtricks_app/features/auth/domain/organization.dart';

enum AuthStatus {
  /// Bootstrapping — stored session being checked.
  unknown,

  unauthenticated,
  authenticated,
}

class AuthState {
  const AuthState({
    required this.status,
    this.user,
    this.submitting = false,
    this.error,
    this.notice,
    this.organizations = const [],
    this.activeOrganizationId,
  });

  const AuthState.unknown() : this(status: AuthStatus.unknown);
  const AuthState.unauthenticated()
      : this(status: AuthStatus.unauthenticated);

  final AuthStatus status;
  final AuthUser? user;
  final bool submitting;

  /// Last failure message for inline display (login/register).
  final String? error;

  /// Success notice (e.g. registration message).
  final String? notice;

  /// Tenants this account belongs to (Phase 17, D-076). Empty = none.
  final List<OrganizationMembership> organizations;

  /// Tenant the device is acting in; null = platform view.
  final String? activeOrganizationId;

  AuthState copyWith({
    AuthStatus? status,
    AuthUser? user,
    bool? submitting,
    String? error,
    String? notice,
    List<OrganizationMembership>? organizations,
    String? activeOrganizationId,
    bool clearError = false,
    bool clearNotice = false,
    bool clearUser = false,
    bool clearActiveOrganization = false,
  }) {
    return AuthState(
      status: status ?? this.status,
      user: clearUser ? null : (user ?? this.user),
      submitting: submitting ?? this.submitting,
      error: clearError ? null : (error ?? this.error),
      notice: clearNotice ? null : (notice ?? this.notice),
      organizations: organizations ?? this.organizations,
      activeOrganizationId: clearActiveOrganization
          ? null
          : (activeOrganizationId ?? this.activeOrganizationId),
    );
  }

  /// The tenant currently in force, or null when acting platform-wide.
  OrganizationMembership? get activeOrganization {
    final id = activeOrganizationId;
    if (id == null) return null;
    for (final org in organizations) {
      if (org.id == id) return org;
    }
    return null;
  }

  /// Switching is only meaningful with more than one membership.
  bool get canSwitchOrganization => organizations.length > 1;
}
