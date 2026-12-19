import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mathtricks_app/app/router/app_router.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers/fakes.dart';

/// D-165: first run parks on onboarding; skipping (or finishing) flips
/// the flag and drops the user on sign-in.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('first run shows onboarding and Skip lands on sign-in',
      (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final repo = FakeAuthRepository(); // no session → signed out
    final cubit = AuthCubit(repo);
    await cubit.bootstrap();
    addTearDown(cubit.close);

    await tester.pumpWidget(
      MaterialApp.router(routerConfig: buildRouter(cubit, prefs: prefs)),
    );
    await tester.pumpAndSettle();

    expect(find.text('Welcome to MathTricks'), findsOneWidget);

    await tester.tap(find.text('Skip'));
    await tester.pumpAndSettle();

    expect(prefs.getBool('onboarded'), isTrue);
    expect(find.text('Welcome back'), findsOneWidget); // login page
  });

  testWidgets('walking all three pages ends at Get started → sign-in',
      (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final repo = FakeAuthRepository();
    final cubit = AuthCubit(repo);
    await cubit.bootstrap();
    addTearDown(cubit.close);

    await tester.pumpWidget(
      MaterialApp.router(routerConfig: buildRouter(cubit, prefs: prefs)),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Never miss a streak'), findsOneWidget);

    await tester.tap(find.text('Get started'));
    await tester.pumpAndSettle();

    expect(prefs.getBool('onboarded'), isTrue);
    expect(find.text('Welcome back'), findsOneWidget);
  });
}
