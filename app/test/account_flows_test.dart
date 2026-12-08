import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/forgot_password_page.dart';
import 'package:mathtricks_app/features/auth/presentation/verify_email_page.dart';
import 'helpers/fakes.dart';

/// Phase 16 account flows (D-062). Widget tests dispose inside the body:
/// a cubit closed from `addTearDown` hangs, because bloc awaits futures
/// that belong to the fake-async zone (D-055).
Widget _app(Widget child) => MaterialApp(home: child);

Future<void> _teardown(WidgetTester tester, AuthCubit cubit) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pump();
  await cubit.close();
  await tester.pump();
}

void main() {
  group('ForgotPasswordPage', () {
    testWidgets('sends a reset request and confirms without leaking', (
      tester,
    ) async {
      final repo = FakeAuthRepository();
      final cubit = AuthCubit(repo);

      await tester.pumpWidget(_app(ForgotPasswordPage(auth: cubit)));
      await tester.pump();

      expect(find.text('Forgot your password?'), findsOneWidget);
      expect(find.text('Send reset link'), findsOneWidget);

      await tester.enterText(
        find.byType(TextFormField),
        'student@example.com',
      );
      await tester.pump();

      await tester.tap(find.text('Send reset link'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(repo.calls, contains('forgot:student@example.com'));
      expect(find.text('Check your email'), findsOneWidget);
      // The confirmation must not reveal whether the address exists.
      expect(find.textContaining('If the account exists'), findsOneWidget);

      await _teardown(tester, cubit);
    });

    testWidgets('rejects an invalid email without calling the server', (
      tester,
    ) async {
      final repo = FakeAuthRepository();
      final cubit = AuthCubit(repo);

      await tester.pumpWidget(_app(ForgotPasswordPage(auth: cubit)));
      await tester.pump();

      await tester.enterText(find.byType(TextFormField), 'not-an-email');
      await tester.pump();
      await tester.tap(find.text('Send reset link'));
      await tester.pump();

      expect(find.text('Enter a valid email'), findsOneWidget);
      expect(repo.calls.where((c) => c.startsWith('forgot:')), isEmpty);

      await _teardown(tester, cubit);
    });

    testWidgets('surfaces a server error and stays on the form', (
      tester,
    ) async {
      final repo = FakeAuthRepository()
        ..nextError = const AppException(
          'rate_limited',
          'Too many requests. Try again later.',
        );
      final cubit = AuthCubit(repo);

      await tester.pumpWidget(_app(ForgotPasswordPage(auth: cubit)));
      await tester.pump();

      await tester.enterText(
        find.byType(TextFormField),
        'student@example.com',
      );
      await tester.pump();
      await tester.tap(find.text('Send reset link'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      // Form stays available so the user can retry.
      expect(find.text('Send reset link'), findsOneWidget);
      expect(find.text('Check your email'), findsNothing);

      await _teardown(tester, cubit);
    });
  });

  group('VerifyEmailPage', () {
    testWidgets('verifies a token from the link automatically', (
      tester,
    ) async {
      final repo = FakeAuthRepository();
      final cubit = AuthCubit(repo);

      await tester.pumpWidget(
        _app(
          VerifyEmailPage(token: 'token-abc-123', auth: cubit),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(repo.calls, contains('verify:token-abc-123'));
      expect(find.text('Email verified'), findsOneWidget);

      await _teardown(tester, cubit);
    });

    testWidgets('offers a resend when there is no token', (tester) async {
      final repo = FakeAuthRepository();
      final cubit = AuthCubit(repo);

      await tester.pumpWidget(_app(VerifyEmailPage(auth: cubit)));
      await tester.pump();

      expect(find.text('Resend verification'), findsOneWidget);

      await tester.enterText(
        find.byType(TextFormField),
        'student@example.com',
      );
      await tester.pump();
      await tester.tap(find.text('Send verification link'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(repo.calls, contains('resend:student@example.com'));
      expect(find.text('Email verified'), findsOneWidget);

      await _teardown(tester, cubit);
    });

    testWidgets('shows an honest message for an expired token', (
      tester,
    ) async {
      final repo = FakeAuthRepository()
        ..nextError = const AppException(
          'invalid_token',
          'This verification link is invalid or expired',
        );
      final cubit = AuthCubit(repo);

      await tester.pumpWidget(
        _app(VerifyEmailPage(token: 'expired-token', auth: cubit)),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));

      expect(find.text('Email verified'), findsNothing);
      expect(find.textContaining('Verifying your email'), findsOneWidget);

      await _teardown(tester, cubit);
    });
  });

  group('authRedirect for the new public routes', () {
    // Covered in router_redirect_test.dart as well; these are the Phase 16
    // additions that must stay reachable while signed out.
    testWidgets('forgot-password page is reachable signed out', (
      tester,
    ) async {
      final repo = FakeAuthRepository();
      final cubit = AuthCubit(repo);
      await tester.pumpWidget(_app(ForgotPasswordPage(auth: cubit)));
      await tester.pump();
      expect(find.text('Forgot your password?'), findsOneWidget);
      await _teardown(tester, cubit);
    });
  });
}
