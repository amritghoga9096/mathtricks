import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';

enum RewardsPhase { loading, failure, loaded }

/// Rewards screen state (D-049).
///
/// The leaderboard loads alongside but fails soft: an empty list keeps
/// the balances/streak/badges render usable (D-050).
class RewardsState {
  const RewardsState._({
    required this.phase,
    required this.snapshot,
    required this.leaderboard,
    required this.error,
  });

  const RewardsState.loading()
      : this._(
          phase: RewardsPhase.loading,
          snapshot: null,
          leaderboard: const [],
          error: null,
        );

  const RewardsState.failure(String message)
      : this._(
          phase: RewardsPhase.failure,
          snapshot: null,
          leaderboard: const [],
          error: message,
        );

  const RewardsState.loaded({
    required RewardsSnapshot snapshot,
    required List<LeaderboardEntry> leaderboard,
  }) : this._(
          phase: RewardsPhase.loaded,
          snapshot: snapshot,
          leaderboard: leaderboard,
          error: null,
        );

  final RewardsPhase phase;
  final RewardsSnapshot? snapshot;
  final List<LeaderboardEntry> leaderboard;
  final String? error;

  RewardsState copyWith({
    RewardsPhase? phase,
    RewardsSnapshot? snapshot,
    List<LeaderboardEntry>? leaderboard,
    String? error,
  }) {
    return RewardsState._(
      phase: phase ?? this.phase,
      snapshot: snapshot ?? this.snapshot,
      leaderboard: leaderboard ?? this.leaderboard,
      error: error,
    );
  }
}
