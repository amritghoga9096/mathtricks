import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/features/rewards/presentation/rewards_cubit.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_page.dart';
import 'package:go_router/go_router.dart';
import 'helpers/fakes.dart';

/// Minimal router for the rewards screen (D-046 pattern).
GoRouter _testRouter({RewardsCubit? cubit}) {
  return GoRouter(
    initialLocation: '/rewards',
    routes: [
      GoRoute(
        path: '/',
        builder: (context, state) =>
            const Scaffold(body: Center(child: Text('HOME'))),
      ),
      GoRoute(
        path: '/rewards',
        builder: (context, state) => RewardsPage(cubit: cubit),
      ),
    ],
  );
}

void main() {
  testWidgets('loaded state renders balances, streak, leaderboard, badges',
      (tester) async {
    // Tall viewport so every section (incl. achievements) is in the
    // tree — avoids scrolling, which hung in this environment.
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);

    final repo = FakeRewardsRepository();
    final cubit = RewardsCubit(repo);
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(_testRouter(cubit: cubit)),
    );
    // No pumpAndSettle here: the loading spinner never settles.
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));
    expect(find.text('250'), findsOneWidget);
    expect(find.text('40'), findsOneWidget);
    expect(find.text('XP'), findsOneWidget);
    expect(find.text('Coins'), findsOneWidget);

    // streak
    expect(find.text('3-day streak'), findsOneWidget);
    expect(find.textContaining('Best: 9 days'), findsOneWidget);

    // leaderboard entries
    expect(find.text('Asha'), findsOneWidget);
    expect(find.text('300 XP'), findsOneWidget);

    // badges + achievements (achievements sit below the fold)
    expect(find.text('First Steps'), findsOneWidget);
    expect(find.text('On Fire'), findsOneWidget);
  });

  testWidgets('failure state shows message and retry works', (tester) async {
    final repo = FakeRewardsRepository()..failRewards = true;
    final cubit = RewardsCubit(repo);
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(_testRouter(cubit: cubit)),
    );
    // Explicit pumps: pumpAndSettle would spin on the loading indicator.
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.text('Cannot reach the server.'), findsOneWidget);

    repo.failRewards = false;
    await tester.tap(find.text('Try again'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));
    expect(find.text('250'), findsOneWidget);
  });

  testWidgets('empty leaderboard shows first-on-the-board hint',
      (tester) async {
    final repo = FakeRewardsRepository()..failLeaderboard = true;
    final cubit = RewardsCubit(repo);
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(_testRouter(cubit: cubit)),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.textContaining('be the first on the board'), findsOneWidget);
    expect(find.text('Asha'), findsNothing);
    // rewards still visible (fails soft)
    expect(find.text('250'), findsOneWidget);
  });
}

/// go_router 18 exposes a `RouterConfig`, so it can be passed straight to
/// `MaterialApp.router(routerConfig:)`.
Widget _app(GoRouter router) => MaterialApp.router(routerConfig: router);
