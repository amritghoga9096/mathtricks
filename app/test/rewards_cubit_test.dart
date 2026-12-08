import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/features/rewards/presentation/rewards_cubit.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_state.dart';
import 'helpers/fakes.dart';

void main() {
  late FakeRewardsRepository repo;
  late RewardsCubit cubit;

  setUp(() {
    repo = FakeRewardsRepository();
    cubit = RewardsCubit(repo);
  });

  tearDown(() => cubit.close());

  test('load → loaded with snapshot + leaderboard', () async {
    await cubit.load();
    final state = cubit.state;
    expect(state.phase, RewardsPhase.loaded);
    expect(state.snapshot!.xpBalance, 250);
    expect(state.snapshot!.streak.currentDaily, 3);
    expect(state.snapshot!.badges, hasLength(1));
    expect(state.leaderboard, hasLength(2));
    expect(state.leaderboard.first.name, 'Asha');
  });

  test('rewards failure → failure state with message', () async {
    repo.failRewards = true;
    await cubit.load();
    expect(cubit.state.phase, RewardsPhase.failure);
    expect(cubit.state.error, contains('Cannot reach'));
  });

  test('leaderboard fails soft — rewards still render (D-050)', () async {
    repo.failLeaderboard = true;
    await cubit.load();
    expect(cubit.state.phase, RewardsPhase.loaded);
    expect(state_snapshotXp(cubit), 250);
    expect(cubit.state.leaderboard, isEmpty);
  });

  test('retry after failure succeeds', () async {
    repo.failRewards = true;
    await cubit.load();
    expect(cubit.state.phase, RewardsPhase.failure);

    repo.failRewards = false;
    await cubit.load();
    expect(cubit.state.phase, RewardsPhase.loaded);
  });
}

int state_snapshotXp(RewardsCubit cubit) => cubit.state.snapshot!.xpBalance;
