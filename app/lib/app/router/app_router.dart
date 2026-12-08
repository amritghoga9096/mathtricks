import 'dart:async';

import 'package:flutter/foundation.dart';

import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'package:mathtricks_app/features/auth/presentation/forgot_password_page.dart';
import 'package:mathtricks_app/features/auth/presentation/login_page.dart';
import 'package:mathtricks_app/features/auth/presentation/register_page.dart';
import 'package:mathtricks_app/features/auth/presentation/reset_password_page.dart';
import 'package:mathtricks_app/features/auth/presentation/splash_page.dart';
import 'package:mathtricks_app/features/auth/presentation/verify_email_page.dart';
import 'package:mathtricks_app/features/categories/presentation/categories_page.dart';
import 'package:mathtricks_app/features/categories/presentation/node_detail_page.dart';
import 'package:mathtricks_app/features/home/presentation/home_page.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_page.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_page.dart';
import 'package:go_router/go_router.dart';

/// Rebuilds the router whenever auth state changes (D-042 guard).
class AuthRouterRefresh extends ChangeNotifier {
  AuthRouterRefresh(this._cubit) {
    _subscription = _cubit.stream.listen((_) => notifyListeners());
  }

  final AuthCubit _cubit;
  late final StreamSubscription<AuthState> _subscription;

  @override
  void dispose() {
    _subscription.cancel();
    super.dispose();
  }
}

/// Auth redirect rules (pure — unit-tested):
/// unknown → /splash · unauthenticated → /login · authenticated → app.
String? authRedirect(AuthStatus status, String location) {
  // Public auth surfaces: reachable while signed out, and never a
  // destination for someone already signed in.
  const authScreens = {
    '/login',
    '/register',
    '/forgot-password',
    '/reset-password',
    '/verify-email',
  };
  final onAuthScreen = authScreens.contains(location);
  switch (status) {
    case AuthStatus.unknown:
      return location == '/splash' ? null : '/splash';
    case AuthStatus.unauthenticated:
      return onAuthScreen ? null : '/login';
    case AuthStatus.authenticated:
      // Splash is a loading park — authenticated users leave it too.
      if (location == '/splash') return '/';
      return onAuthScreen ? '/' : null;
  }
}

/// Application router (go_router — D-010/D-040), auth-aware since
/// Phase 11 (D-042).
GoRouter buildRouter(AuthCubit auth) {
  return GoRouter(
    initialLocation: '/splash',
    refreshListenable: AuthRouterRefresh(auth),
    redirect: (context, state) =>
        authRedirect(auth.state.status, state.uri.path),
    routes: [
      GoRoute(
        path: '/splash',
        name: 'splash',
        builder: (context, state) => const SplashPage(),
      ),
      GoRoute(
        path: '/',
        name: 'home',
        builder: (context, state) => const HomePage(),
      ),
      GoRoute(
        path: '/login',
        name: 'login',
        builder: (context, state) => LoginPage(auth: auth),
      ),
      GoRoute(
        path: '/register',
        name: 'register',
        builder: (context, state) => RegisterPage(auth: auth),
      ),
      // --- account recovery / verification (Phase 16, D-062) ---
      GoRoute(
        path: '/forgot-password',
        name: 'forgotPassword',
        builder: (context, state) => ForgotPasswordPage(auth: auth),
      ),
      GoRoute(
        path: '/reset-password',
        name: 'resetPassword',
        // The token is read but never stored — the web page changes the
        // password; this screen explains the hand-off.
        builder: (context, state) => ResetPasswordPage(
          token: state.uri.queryParameters['token'],
        ),
      ),
      GoRoute(
        path: '/verify-email',
        name: 'verifyEmail',
        builder: (context, state) => VerifyEmailPage(
          token: state.uri.queryParameters['token'],
          auth: auth,
        ),
      ),
      // --- core loop (Phase 12, D-045) ---
      GoRoute(
        path: '/categories',
        name: 'categories',
        builder: (context, state) => const CategoriesPage(),
      ),
      GoRoute(
        path: '/node/:nodeId',
        name: 'node',
        builder: (context, state) => NodeDetailPage(
          nodeId: state.pathParameters['nodeId'] ?? '',
        ),
      ),
      GoRoute(
        path: '/rewards',
        builder: (context, state) => const RewardsPage(),
      ),
      GoRoute(
        path: '/practice/:nodeId',
        name: 'practice',
        builder: (context, state) => PracticePage(
          nodeId: state.pathParameters['nodeId'] ?? '',
        ),
      ),
    ],
  );
}
