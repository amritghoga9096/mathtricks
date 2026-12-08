import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/features/rewards/presentation/rewards_cubit.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_page.dart';
import 'helpers/fakes.dart';

/// Debug markers: if a test ever hangs, the printed step shows where.
void _step(String name) => debugPrint('REWARDS_STEP: $name');

/// Rewards screen is self-contained (no navigation), so tests mount it
/// directly — no router needed (D-046 injection pattern).
Widget _app({RewardsCubit? cubit}) => MaterialApp(
      home: RewardsPage(cubit: cubit),
    );

void main() {
  testWidgets('loaded state renders balances, streak, leaderboard, badges',
      timeout: const Timeout(Duration(seconds: 30)), (tester) async {
    _step('start');
    final repo = FakeRewardsRepository();
    final cubit = RewardsCubit(repo);
    addTearDown(cubit.close);

    // Pre-load so the very first frame is the loaded view — no spinner, no
    // repeated indicator animation (pumpAndSettle can never settle on it).
    await cubit.load();
    _step('loaded');

    await tester.pumpWidget(_app(cubit: cubit));
    await tester.pump();
    _step('pumped');

    // balances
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

    // badges (First Steps) — achievements (On Fire) sit further down the
    // list, so a single drag reveals them.
    expect(find.text('First Steps'), findsOneWidget);
    _step('before drag');
    await tester.drag(find.byType(ListView), const Offset(0, -400));
    await tester.pump();
    _step('after drag');
    expect(find.text('On Fire'), findsOneWidget);
    _step('done');
  });

  testWidgets('failure state shows message and retry works',
      timeout: const Timeout(Duration(seconds: 30)), (tester) async {
    _step('start fail');
    final repo = FakeRewardsRepository()..failRewards = true;
    final cubit = RewardsCubit(repo);
    addTearDown(cubit.close);

    await cubit.load();
    _step('failed loaded');

    await tester.pumpWidget(_app(cubit: cubit));
    await tester.pump();
    _step('pumped');

    expect(find.text('Cannot reach the server.'), findsOneWidget);

    repo.failRewards = false;
    await tester.tap(find.text('Try again'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    _step('retried');

    expect(find.text('250'), findsOneWidget);
    _step('done');
  });

  testWidgets('empty leaderboard shows first-on-the-board hint',
      timeout: const Timeout(Duration(seconds: 30)), (tester) async {
    _step('start empty');
    final repo = FakeRewardsRepository()..failLeaderboard = true;
    final cubit = RewardsCubit(repo);
    addTearDown(cubit.close);

    await cubit.load();
    _step('loaded');

    await tester.pumpWidget(_app(cubit: cubit));
    await tester.pump();
    _step('pumped');

    expect(find.textContaining('be the first on the board'), findsOneWidget);
    expect(find.text('Asha'), findsNothing);
    // rewards still visible (fails soft)
    expect(find.text('250'), findsOneWidget);
    _step('done');
  });
}
