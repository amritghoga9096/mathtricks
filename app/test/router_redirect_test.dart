import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/app/router/app_router.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';

void main() {
  test('unknown status always parks on /splash', () {
    expect(authRedirect(AuthStatus.unknown, '/splash'), isNull);
    expect(authRedirect(AuthStatus.unknown, '/login'), '/splash');
    expect(authRedirect(AuthStatus.unknown, '/'), '/splash');
  });

  test('unauthenticated users are sent to /login', () {
    expect(authRedirect(AuthStatus.unauthenticated, '/'), '/login');
    // Register stays reachable while signed out (sign-up flow).
    expect(authRedirect(AuthStatus.unauthenticated, '/register'), isNull);
    expect(authRedirect(AuthStatus.unauthenticated, '/login'), isNull);
  });

  test('account-recovery screens stay reachable while signed out', () {
    // Phase 16: these links arrive from email, often on a signed-out device.
    for (final path in const [
      '/forgot-password',
      '/reset-password',
      '/verify-email',
    ]) {
      expect(
        authRedirect(AuthStatus.unauthenticated, path),
        isNull,
        reason: '$path must not bounce to /login',
      );
      // ...and a signed-in user is sent back into the app.
      expect(authRedirect(AuthStatus.authenticated, path), '/');
    }
  });

  test('authenticated users leave auth screens for /', () {
    expect(authRedirect(AuthStatus.authenticated, '/login'), '/');
    expect(authRedirect(AuthStatus.authenticated, '/register'), '/');
    expect(authRedirect(AuthStatus.authenticated, '/'), isNull);
  });
}
