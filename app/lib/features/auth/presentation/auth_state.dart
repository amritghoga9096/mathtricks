import 'package:mathtricks_app/features/auth/domain/auth_user.dart';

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

  AuthState copyWith({
    AuthStatus? status,
    AuthUser? user,
    bool? submitting,
    String? error,
    String? notice,
    bool clearError = false,
    bool clearNotice = false,
    bool clearUser = false,
  }) {
    return AuthState(
      status: status ?? this.status,
      user: clearUser ? null : (user ?? this.user),
      submitting: submitting ?? this.submitting,
      error: clearError ? null : (error ?? this.error),
      notice: clearNotice ? null : (notice ?? this.notice),
    );
  }
}
