import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/app/router/app_router.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'package:go_router/go_router.dart';
import 'helpers/fakes.dart';

Future<WidgetTester> _pumpSignedOut(WidgetTester tester) async {
  final repo = FakeAuthRepository();
  final cubit = AuthCubit(repo);
  await cubit.bootstrap();
  addTearDown(cubit.close);
  await tester.pumpWidget(
    _app(buildRouter(cubit)),
  );
  await tester.pumpAndSettle();
  return tester;
}

void main() {
  testWidgets('splash while unknown, then signed-out → login',
      (tester) async {
    final repo = FakeAuthRepository();
    final cubit = AuthCubit(repo); // never bootstrapped → unknown
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(buildRouter(cubit)),
    );
    await tester.pump();
    expect(find.text('MathTricks'), findsOneWidget); // splash label
    expect(find.byType(CircularProgressIndicator), findsOneWidget);

    await cubit.bootstrap();
    await tester.pumpAndSettle();
    expect(find.widgetWithText(FilledButton, 'Sign in'), findsOneWidget);
  });

  testWidgets('signed-in user lands on home', (tester) async {
    final repo = FakeAuthRepository()
      ..session = FakeAuthRepository.testUser;
    final cubit = AuthCubit(repo);
    await cubit.bootstrap();
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(buildRouter(cubit)),
    );
    await tester.pumpAndSettle();
    expect(find.text('MathTricks'), findsOneWidget); // home app bar
    expect(find.text('Offline-first math practice'), findsOneWidget);
  });

  testWidgets('login form signs in and routes home', (tester) async {
    await _pumpSignedOut(tester);
    expect(find.widgetWithText(FilledButton, 'Sign in'), findsOneWidget);

    await tester.enterText(
      find.byType(TextFormField).at(0),
      'student@example.com',
    );
    await tester.enterText(find.byType(TextFormField).at(1), 'pw123456');
    await tester.pump(); // let validation rebuild and enable the button
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();

    expect(find.text('Offline-first math practice'), findsOneWidget);
  });

  testWidgets('login failure shows the server message inline',
      (tester) async {
    final repo = FakeAuthRepository()
      ..nextError = const AppException(
        'unauthorized',
        'Invalid email or password',
        statusCode: 401,
      );
    final cubit = AuthCubit(repo);
    await cubit.bootstrap();
    addTearDown(cubit.close);
    await tester.pumpWidget(
      _app(buildRouter(cubit)),
    );
    await tester.pumpAndSettle();

    await tester.enterText(
      find.byType(TextFormField).at(0),
      'student@example.com',
    );
    await tester.enterText(find.byType(TextFormField).at(1), 'wrong');
    await tester.pump(); // let validation rebuild and enable the button
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();

    expect(find.widgetWithText(FilledButton, 'Sign in'), findsOneWidget); // still on login
    expect(find.text('Invalid email or password'), findsOneWidget);
    expect(cubit.state.status, AuthStatus.unauthenticated);

    // drain the SnackBar auto-dismiss timer (pending timers fail tests)
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();
  });

  testWidgets('register flow shows the success notice and returns to '
      'login', (tester) async {
    await _pumpSignedOut(tester);
    await tester.tap(find.text('Create an account'));
    await tester.pumpAndSettle();
    expect(find.widgetWithText(FilledButton, 'Create account'), findsOneWidget);

    await tester.enterText(
      find.byType(TextFormField).at(0),
      'New Student',
    );
    await tester.enterText(
      find.byType(TextFormField).at(1),
      'new@x.y',
    );
    await tester.enterText(
      find.byType(TextFormField).at(2),
      'longenough1A',
    );
    await tester.enterText(
      find.byType(TextFormField).at(3),
      'longenough1A',
    );
    await tester.pump(); // let validation rebuild and enable the button
    await tester.tap(find.widgetWithText(FilledButton, 'Create account'));
    await tester.pumpAndSettle();

    expect(find.textContaining('verify your email'), findsOneWidget);

    await tester.tap(find.widgetWithText(FilledButton, 'Go to sign in'));
    await tester.pumpAndSettle();
    expect(find.text('Welcome back'), findsOneWidget);
  });
}

/// go_router 2.5.x exposes delegate + parser (no RouterConfig) — wire
/// MaterialApp.router the way go_router's own example does.
Widget _app(GoRouter router) => MaterialApp.router(routerConfig: router);
