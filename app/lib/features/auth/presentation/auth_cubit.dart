import 'package:flutter_bloc/flutter_bloc.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/auth/domain/auth_repository.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';

/// Auth state holder: bootstrap, login, register, logout (D-042).
class AuthCubit extends Cubit<AuthState> {
  AuthCubit(this._repository) : super(const AuthState.unknown());

  final AuthRepository _repository;

  /// Validate the stored session once at app start.
  Future<void> bootstrap() async {
    try {
      final user = await _repository.restoreSession();
      if (user == null) {
        emit(const AuthState.unauthenticated());
      } else {
        emit(AuthState(status: AuthStatus.authenticated, user: user));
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
    emit(const AuthState.unauthenticated());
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
