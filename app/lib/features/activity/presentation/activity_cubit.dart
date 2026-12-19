import 'package:bloc/bloc.dart';
import 'package:drift/drift.dart';

import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/features/activity/presentation/activity_state.dart';

/// My Activity (D-164): local practice sessions with running totals.
///
/// Reads `local_sessions` — the same rows the sync engine drains — so the
/// screen works fully offline, which is the point of the app.
class ActivityCubit extends Cubit<ActivityState> {
  ActivityCubit(this._db) : super(const ActivityState.loading());

  static const _listLimit = 50;

  final AppDatabase _db;

  Future<void> load() async {
    emit(const ActivityState.loading());
    try {
      final rows = await (_db.select(_db.localSessions)
            ..orderBy([
              (t) => OrderingTerm(
                    expression: t.createdAt,
                    mode: OrderingMode.desc,
                  ),
            ]))
          .get();

      var answered = 0;
      var correct = 0;
      for (final row in rows) {
        answered += row.answered;
        correct += row.correctCount;
      }

      emit(ActivityState.loaded(
        sessions: rows.take(_listLimit).toList(),
        totalSessions: rows.length,
        totalAnswered: answered,
        totalCorrect: correct,
      ));
    } catch (error) {
      emit(ActivityState.failure('Could not read local activity: $error'));
    }
  }
}
