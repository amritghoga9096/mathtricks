import 'package:mathtricks_app/core/database/app_database.dart';

/// Phase state for the activity screen (D-164).
class ActivityState {
  const ActivityState.loading()
      : this._(
          phase: ActivityPhase.loading,
          sessions: const [],
          totalSessions: 0,
          totalAnswered: 0,
          totalCorrect: 0,
        );

  const ActivityState.failure(String message)
      : this._(
          phase: ActivityPhase.failure,
          sessions: const [],
          totalSessions: 0,
          totalAnswered: 0,
          totalCorrect: 0,
          error: message,
        );

  const ActivityState.loaded({
    required List<LocalSession> sessions,
    required int totalSessions,
    required int totalAnswered,
    required int totalCorrect,
  }) : this._(
          phase: ActivityPhase.loaded,
          sessions: sessions,
          totalSessions: totalSessions,
          totalAnswered: totalAnswered,
          totalCorrect: totalCorrect,
        );

  const ActivityState._({
    required this.phase,
    required this.sessions,
    required this.totalSessions,
    required this.totalAnswered,
    required this.totalCorrect,
    this.error,
  });

  final ActivityPhase phase;

  /// Most recent sessions first — capped in the cubit.
  final List<LocalSession> sessions;
  final int totalSessions;
  final int totalAnswered;
  final int totalCorrect;
  final String? error;

  /// Answered-question accuracy in percent; -1 when nothing answered yet.
  int get accuracyPercent =>
      totalAnswered == 0 ? -1 : (totalCorrect * 100 / totalAnswered).round();
}

enum ActivityPhase { loading, failure, loaded }
