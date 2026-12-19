import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mathtricks_app/app/router/app_router.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers/fakes.dart';

/// D-164: the shell's bottom navigation actually moves between tabs and
/// the profile shows the signed-in identity.
void main() {
  testWidgets('bottom navigation moves between the five tabs',
      (tester) async {
    SharedPreferences.setMockInitialValues({'onboarded': true});
    final repo = FakeAuthRepository()
      ..session = FakeAuthRepository.testUser;
    final cubit = AuthCubit(repo);
    await cubit.bootstrap();
    addTearDown(cubit.close);

    await tester.pumpWidget(
      MaterialApp.router(routerConfig: buildRouter(cubit)),
    );
    await tester.pumpAndSettle();

    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.text('Offline-first math practice'), findsOneWidget);

    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    expect(find.text('Test Student'), findsOneWidget);
    expect(find.text('student@example.com'), findsOneWidget);

    await tester.tap(find.text('Activity'));
    await tester.pumpAndSettle();
    expect(find.text('My activity'), findsOneWidget);
    expect(find.text('No activity yet'), findsOneWidget);

    await tester.tap(find.text('Home'));
    await tester.pumpAndSettle();
    expect(find.text('Offline-first math practice'), findsOneWidget);
  });
}
