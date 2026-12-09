import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/auth/domain/organization.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'package:mathtricks_app/features/auth/presentation/organization_switcher.dart';
import 'helpers/fakes.dart';

/// Phase 17 tenant switcher (D-076). Widget tests dispose inside the body:
/// a cubit closed from `addTearDown` hangs in the fake-async zone (D-055).

const _orgA = OrganizationMembership(
  id: 'org-a',
  name: 'Alpha School',
  slug: 'alpha',
  status: 'active',
  role: 'org_owner',
);

const _orgB = OrganizationMembership(
  id: 'org-b',
  name: 'Beta School',
  slug: 'beta',
  status: 'suspended',
  role: 'teacher',
);

Widget _host(AuthCubit cubit) => MaterialApp(
      home: Scaffold(
        appBar: AppBar(
          title: const Text('MathTricks'),
          actions: [OrganizationSwitcherAction(auth: cubit)],
        ),
      ),
    );

Future<void> _teardown(WidgetTester tester, AuthCubit cubit) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pump();
  await cubit.close();
  await tester.pump();
}

void main() {
  testWidgets('no organizations means no switcher at all', (tester) async {
    final repo = FakeAuthRepository();
    final cubit = AuthCubit(repo);

    await tester.pumpWidget(_host(cubit));
    await tester.pump();

    // Solo learners keep the plain bar — an empty menu would be noise.
    expect(find.byIcon(Icons.school_outlined), findsNothing);
    expect(find.text('Alpha School'), findsNothing);

    await _teardown(tester, cubit);
  });

  testWidgets('a single membership is a label, not a menu', (tester) async {
    final repo = FakeAuthRepository()..organizations = const [_orgA];
    final cubit = AuthCubit(repo);
    await cubit.loadOrganizations();

    await tester.pumpWidget(_host(cubit));
    await tester.pump();

    expect(find.text('Alpha School'), findsOneWidget);
    // Nothing to switch to, so no interactive control.
    expect(find.byIcon(Icons.school_outlined), findsNothing);

    await _teardown(tester, cubit);
  });

  testWidgets('two memberships open a menu and switch the tenant', (
    tester,
  ) async {
    final repo = FakeAuthRepository()..organizations = const [_orgA, _orgB];
    final cubit = AuthCubit(repo);
    await cubit.loadOrganizations();

    await tester.pumpWidget(_host(cubit));
    await tester.pump();

    await tester.tap(find.byIcon(Icons.school_outlined));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(find.text('Alpha School'), findsWidgets);
    expect(find.textContaining('Beta School'), findsWidgets);
    expect(find.text('Platform content'), findsOneWidget);

    // A suspended tenant is listed but marked, not hidden.
    expect(find.textContaining('(suspended)'), findsOneWidget);

    await tester.tap(find.textContaining('Beta School').last);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(repo.calls, contains('selectOrg:org-b'));
    expect(cubit.state.activeOrganizationId, 'org-b');

    await _teardown(tester, cubit);
  });

  testWidgets('platform option clears the tenant', (tester) async {
    final repo = FakeAuthRepository()..organizations = const [_orgA, _orgB];
    final cubit = AuthCubit(repo);
    await cubit.loadOrganizations();

    await tester.pumpWidget(_host(cubit));
    await tester.pump();
    await tester.tap(find.byIcon(Icons.school_outlined));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    await tester.tap(find.text('Platform content'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(repo.calls, contains('selectOrg:platform'));
    expect(cubit.state.activeOrganization, isNull);

    await _teardown(tester, cubit);
  });

  group('cubit tenant reconciliation', () {
    test('a stale stored tenant is discarded, not sent', () async {
      // The server would 403 an unknown tenant; the app should simply fall
      // back instead of looking broken.
      final repo = FakeAuthRepository()
        ..organizations = const [_orgA]
        ..activeOrg = 'org-gone';
      final cubit = AuthCubit(repo);

      await cubit.loadOrganizations();

      expect(cubit.state.organizations.length, 1);
      // One membership auto-selects, so this is not "platform" — but it is
      // the membership, never the stale id.
      expect(cubit.state.activeOrganizationId, 'org-a');
      expect(repo.activeOrg, 'org-a');

      await cubit.close();
    });

    test('a stored tenant that still matches is kept', () async {
      final repo = FakeAuthRepository()
        ..organizations = const [_orgA, _orgB]
        ..activeOrg = 'org-b';
      final cubit = AuthCubit(repo);

      await cubit.loadOrganizations();

      expect(cubit.state.activeOrganizationId, 'org-b');
      expect(cubit.state.canSwitchOrganization, isTrue);

      await cubit.close();
    });

    test('two memberships with nothing stored stay platform-scoped', () async {
      final repo = FakeAuthRepository()..organizations = const [_orgA, _orgB];
      final cubit = AuthCubit(repo);

      await cubit.loadOrganizations();

      expect(cubit.state.activeOrganizationId, isNull);
      expect(cubit.state.canSwitchOrganization, isTrue);

      await cubit.close();
    });

    test('switching to an unknown organization is ignored', () async {
      final repo = FakeAuthRepository()..organizations = const [_orgA];
      final cubit = AuthCubit(repo);
      await cubit.loadOrganizations();

      await cubit.selectOrganization('org-someone-else');

      expect(cubit.state.activeOrganizationId, isNot('org-someone-else'));
      expect(
        repo.calls.where((c) => c == 'selectOrg:org-someone-else'),
        isEmpty,
      );

      await cubit.close();
    });

    test('a failing tenant list does not break the app', () async {
      final repo = FakeAuthRepository()
        ..orgError = const AppException('network', 'Offline');
      final cubit = AuthCubit(repo);

      await cubit.loadOrganizations();

      expect(cubit.state.organizations, isEmpty);
      expect(cubit.state.activeOrganizationId, isNull);

      await cubit.close();
    });

    test('switching notifies the tenant bus exactly once', () async {
      // Pages holding tenant-scoped data (content tree, rewards) listen to
      // this bus; a silent switch would leave the old school's data on
      // screen (D-076).
      final repo = FakeAuthRepository()..organizations = const [_orgA, _orgB];
      var notified = 0;
      final cubit = AuthCubit(repo, onTenantChanged: () => notified++);
      await cubit.loadOrganizations();

      await cubit.selectOrganization('org-b');

      expect(notified, 1);

      await cubit.close();
    });

    test('loadOrganizations does not notify — nothing changed yet', () async {
      final repo = FakeAuthRepository()..organizations = const [_orgA];
      var notified = 0;
      final cubit = AuthCubit(repo, onTenantChanged: () => notified++);

      await cubit.loadOrganizations();

      expect(notified, 0);

      await cubit.close();
    });

    test('a rejected switch does not notify', () async {
      final repo = FakeAuthRepository()..organizations = const [_orgA];
      var notified = 0;
      final cubit = AuthCubit(repo, onTenantChanged: () => notified++);
      await cubit.loadOrganizations();

      await cubit.selectOrganization('org-not-mine');

      expect(notified, 0);

      await cubit.close();
    });

    test('logout clears the tenant choice with the tokens', () async {
      final repo = FakeAuthRepository()
        ..organizations = const [_orgA, _orgB]
        ..activeOrg = 'org-a';
      final cubit = AuthCubit(repo);
      await cubit.loadOrganizations();

      await cubit.logout();

      // The next person on this device must not inherit a school.
      expect(repo.activeOrg, isNull);
      expect(cubit.state.status, AuthStatus.unauthenticated);

      await cubit.close();
    });
  });
}
