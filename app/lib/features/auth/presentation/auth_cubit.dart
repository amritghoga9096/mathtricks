import 'package:flutter_bloc/flutter_bloc.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/auth/domain/auth_repository.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';

/// Auth state holder: bootstrap, login, register, logout (D-042).
class AuthCubit extends Cubit<AuthState> {
  AuthCubit(this._repository, {this.onTenantChanged})
      : super(const AuthState.unknown());

  final AuthRepository _repository;

  /// Called after a successful switch so pages holding tenant-scoped data can
  /// re-fetch (D-076). Optional so tests and minimal harnesses need nothing.
  final void Function()? onTenantChanged;

  /// Validate the stored session once at app start.
  Future<void> bootstrap() async {
    try {
      final user = await _repository.restoreSession();
      if (user == null) {
        emit(const AuthState.unauthenticated());
      } else {
        emit(AuthState(status: AuthStatus.authenticated, user: user));
        await loadOrganizations();
      }
    } catch (_) {
      // Offline or server unreachable — treat as unauthenticated for
      // navigation; the app remains usable offline (offline-first).
      emit(const AuthState.unauthenticated());
    }
  }

  Future<bool> login({
    required String email,
    required String password,
  }) async {
    emit(state.copyWith(
      submitting: true,
      clearError: true,
      clearNotice: true,
    ));
    try {
      final session = await _repository.login(
        email: email,
        password: password,
      );
      emit(AuthState(
        status: AuthStatus.authenticated,
        user: session.user,
      ));
      return true;
    } on AppException catch (error) {
      emit(state.copyWith(
        submitting: false,
        error: error.message,
      ));
      return false;
    } catch (_) {
      emit(state.copyWith(
        submitting: false,
        error: 'Something went wrong. Please try again.',
      ));
      return false;
    }
  }

  Future<bool> register({
    required String email,
    required String password,
    required String displayName,
  }) async {
    emit(state.copyWith(
      submitting: true,
      clearError: true,
      clearNotice: true,
    ));
    try {
      final message = await _repository.register(
        email: email,
        password: password,
        displayName: displayName,
      );
      emit(state.copyWith(
        submitting: false,
        clearUser: true,
        notice: message,
      ));
      return true;
    } on AppException catch (error) {
      emit(state.copyWith(
        submitting: false,
        error: error.message,
      ));
      return false;
    } catch (_) {
      emit(state.copyWith(
        submitting: false,
        error: 'Something went wrong. Please try again.',
      ));
      return false;
    }
  }

  Future<void> logout() async {
    await _repository.logout();
    // The tenant choice is session state: clearing it with the tokens keeps
    // the next person on this device from inheriting someone else's school.
    await _repository.selectOrganization(null);
    emit(const AuthState.unauthenticated());
  }

  // --- tenants (Phase 17, D-076) -----------------------------------------

  /// Loads memberships and reconciles the stored tenant choice.
  ///
  /// A stored id that no longer matches a membership is discarded rather
  /// than sent: the server would answer 403 for it, and the app would look
  /// broken instead of simply falling back.
  Future<void> loadOrganizations() async {
    try {
      final orgs = await _repository.myOrganizations();
      final stored = await _repository.readActiveOrganization();
      final valid = orgs.any((org) => org.id == stored) ? stored : null;
      if (valid == null && stored != null) {
        await _repository.selectOrganization(null);
      }
      final active = valid ?? (orgs.length == 1 ? orgs.first.id : null);
      if (active != null && active != valid) {
        await _repository.selectOrganization(active);
      }
      emit(state.copyWith(
        organizations: orgs,
        activeOrganizationId: active,
        clearActiveOrganization: active == null,
      ));
    } on AppException {
      // A tenant list is not worth blocking the app for; the platform view
      // still works, and the next successful call will refresh it.
      emit(state.copyWith(organizations: const []));
    }
  }

  /// Switches tenant and reloads dependent data.
  Future<void> selectOrganization(String? organizationId) async {
    if (organizationId != null &&
        !state.organizations.any((org) => org.id == organizationId)) {
      return; // never switch to something we are not a member of
    }
    await _repository.selectOrganization(organizationId);
    emit(AuthState(
      status: state.status,
      user: state.user,
      organizations: state.organizations,
      activeOrganizationId: organizationId,
    ));
    onTenantChanged?.call();
  }

  // --- account recovery / verification (Phase 16) ------------------------
  //
  // These never change [AuthStatus]: a password reset request must not sign
  // anyone in or out, and the reset form only needs submitting/error/notice.

  Future<bool> requestPasswordReset({required String email}) async {
    emit(state.copyWith(
      submitting: true,
      clearError: true,
      clearNotice: true,
    ));
    try {
      final message = await _repository.requestPasswordReset(email: email);
      emit(state.copyWith(submitting: false, notice: message));
      return true;
    } on AppException catch (error) {
      emit(state.copyWith(submitting: false, error: error.message));
      return false;
    } catch (_) {
      emit(state.copyWith(
        submitting: false,
        error: 'Something went wrong. Please try again.',
      ));
      return false;
    }
  }

  Future<bool> verifyEmail({required String token}) async {
    emit(state.copyWith(
      submitting: true,
      clearError: true,
      clearNotice: true,
    ));
    try {
      final message = await _repository.verifyEmail(token: token);
      emit(state.copyWith(submitting: false, notice: message));
      return true;
    } on AppException catch (error) {
      emit(state.copyWith(submitting: false, error: error.message));
      return false;
    } catch (_) {
      emit(state.copyWith(
        submitting: false,
        error: 'Something went wrong. Please try again.',
      ));
      return false;
    }
  }

  Future<bool> resendVerification({required String email}) async {
    emit(state.copyWith(
      submitting: true,
      clearError: true,
      clearNotice: true,
    ));
    try {
      final message = await _repository.resendVerification(email: email);
      emit(state.copyWith(submitting: false, notice: message));
      return true;
    } on AppException catch (error) {
      emit(state.copyWith(submitting: false, error: error.message));
      return false;
    } catch (_) {
      emit(state.copyWith(
        submitting: false,
        error: 'Something went wrong. Please try again.',
      ));
      return false;
    }
  }
}
