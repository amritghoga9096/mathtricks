import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';

/// Gamification reads for the student app (Phase 14, D-049).
abstract class RewardsRepository {
  /// GET /me/rewards — balances, streak, badges, achievements.
  Future<RewardsSnapshot> getRewards();

  /// GET /leaderboard?days=7 — top learners by recent XP.
  Future<List<LeaderboardEntry>> getLeaderboard();
}
