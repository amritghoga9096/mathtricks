import 'package:flutter_bloc/flutter_bloc.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_repository.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_state.dart';

/// Loads balances/streak/badges + leaderboard (D-049).
class RewardsCubit extends Cubit<RewardsState> {
  RewardsCubit(this._repository) : super(const RewardsState.loading());

  final RewardsRepository _repository;

  Future<void> load() async {
    emit(const RewardsState.loading());
    try {
      final snapshot = await _repository.getRewards();
      // Leaderboard fails soft (D-050): rewards stay usable.
      List<LeaderboardEntry> leaderboard = const [];
      try {
        leaderboard = await _repository.getLeaderboard();
      } on AppException {
        leaderboard = const [];
      }
      emit(RewardsState.loaded(
        snapshot: snapshot,
        leaderboard: leaderboard,
      ));
    } on AppException catch (error) {
      emit(RewardsState.failure(error.message));
    } catch (_) {
      emit(const RewardsState.failure('Something went wrong.'));
    }
  }
}
