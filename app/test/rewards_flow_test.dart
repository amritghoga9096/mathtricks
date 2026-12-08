import 'package:flutter/foundation.dart' show debugPrintSynchronously;
import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/features/rewards/presentation/rewards_cubit.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_page.dart';
import 'helpers/fakes.dart';

/// Debug markers: if a test ever hangs, the last printed step shows where.
///
/// Uses the synchronous printer on purpose — `debugPrint` throttles with
/// Timers, which a widget test would still have pending at teardown.
void _step(String name) => debugPrintSynchronously('REWARDS_STEP: $name');

/// Rewards screen is self-contained (no navigation), so tests mount it
/// directly — no router needed (D-046 injection pattern).
Widget _app({RewardsCubit? cubit}) => MaterialApp(
      home: RewardsPage(cubit: cubit),
    );

/// Tears the screen down inside the pumped zone.
///
/// Everything that can outlive the test body (the injected cubit, the
/// RefreshIndicator's tickers, a drag's scroll simulation) is disposed here
/// rather than in `addTearDown`: teardown callbacks run with no fake-async
/// pumping, so awaiting a cubit close there hangs the whole test.
Future<void> _teardown(WidgetTester tester, RewardsCubit cubit) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pump();
  // The page only closes a cubit it created, so the test closes its own.
  await cubit.close();
  await tester.pump();
}

void main() {
  testWidgets('loaded state renders balances, streak, leaderboard, badges',
      timeout: const Timeout(Duration(seconds: 30)), (tester) async {
    _step('start');
    final repo = FakeRewardsRepository();
    final cubit = RewardsCubit(repo);

    // Pre-load so the first frame is already the loaded view — no spinner,
    // whose repeating indicator means pumpAndSettle can never settle.
    await cubit.load();
    _step('loaded');

    await tester.pumpWidget(_app(cubit: cubit));
    await tester.pump();
    _step('pumped');

    // balances
    expect(find.text('250'), findsOneWidget,
        reason: 'XP balance should render');
    expect(find.text('40'), findsOneWidget,
        reason: 'coin balance should render');
    expect(find.text('XP'), findsOneWidget);
    expect(find.text('Coins'), findsOneWidget);

    // streak
    expect(find.text('3-day streak'), findsOneWidget,
        reason: 'streak tile shows the current run');
    expect(find.textContaining('Best: 9 days'), findsOneWidget);

    // leaderboard entries
    expect(find.text('Asha'), findsOneWidget);
    expect(find.text('300 XP'), findsOneWidget);

    // badges (First Steps) — achievements (On Fire) sit further down the
    // list, so one drag reveals them.
    expect(find.text('First Steps'), findsOneWidget);
    _step('before drag');
    await tester.drag(find.byType(ListView), const Offset(0, -400));
    await tester.pump();
    _step('after drag');
    expect(find.text('On Fire'), findsOneWidget);

    await _teardown(tester, cubit);
    _step('done');
  });

  testWidgets('failure state shows message and retry works',
      timeout: const Timeout(Duration(seconds: 30)), (tester) async {
    _step('start fail');
    final repo = FakeRewardsRepository()..failRewards = true;
    final cubit = RewardsCubit(repo);

    await cubit.load();
    _step('failed loaded');

    await tester.pumpWidget(_app(cubit: cubit));
    await tester.pump();
    _step('pumped');

    expect(find.text('Cannot reach the server.'), findsOneWidget,
        reason: 'AppException message is surfaced as-is');

    repo.failRewards = false;
    await tester.tap(find.text('Try again'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    _step('retried');

    expect(find.text('250'), findsOneWidget,
        reason: 'retry loads the balances again');

    await _teardown(tester, cubit);
    _step('done');
  });

  testWidgets('empty leaderboard shows first-on-the-board hint',
      timeout: const Timeout(Duration(seconds: 30)), (tester) async {
    _step('start empty');
    final repo = FakeRewardsRepository()..failLeaderboard = true;
    final cubit = RewardsCubit(repo);

    await cubit.load();
    _step('loaded');

    await tester.pumpWidget(_app(cubit: cubit));
    await tester.pump();
    _step('pumped');

    expect(find.textContaining('be the first on the board'), findsOneWidget);
    expect(find.text('Asha'), findsNothing,
        reason: 'leaderboard failure fails soft to an empty list');
    // rewards still visible (fails soft)
    expect(find.text('250'), findsOneWidget);

    await _teardown(tester, cubit);
    _step('done');
  });
}
