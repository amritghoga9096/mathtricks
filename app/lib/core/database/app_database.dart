import 'package:drift/drift.dart';

import 'package:mathtricks_app/core/database/tables/app_prefs.dart';
import 'package:mathtricks_app/core/database/tables/content_cache.dart';
import 'package:mathtricks_app/core/database/tables/sync_queue.dart';
import 'package:mathtricks_app/core/database/tables/user_progress_local.dart';

part 'app_database.g.dart';

/// Local-first database (OFFLINE_SYNC_DESIGN §2 — user progress store).
///
/// Two stores stay strictly separated: content cache rows arrive with
/// the download phase; everything user-appendable lives here.
///
/// NOTE: `app_database.g.dart` is generated locally with
/// `dart run build_runner build --delete-conflicting-outputs`
/// (D-039 — no codegen output exists in the authoring environment).
@DriftDatabase(tables: [
  SyncQueue,
  CachedNodes,
  CachedQuestions,
  LocalSessions,
  AppPrefs,
])
class AppDatabase extends _$AppDatabase {
  AppDatabase(super.executor);

  @override
  int get schemaVersion => 2;

  @override
  MigrationStrategy get migration => MigrationStrategy(
        onCreate: (m) async {
          await m.createAll();
        },
        onUpgrade: (m, from, to) async {
          // v1 → v2 (Phase 13): content cache, local sessions, prefs,
          // quarantine reason on the sync queue.
          if (from < 2) {
            await m.createTable(cachedNodes);
            await m.createTable(cachedQuestions);
            await m.createTable(localSessions);
            await m.createTable(appPrefs);
            await m.addColumn(syncQueue, syncQueue.lastError);
          }
        },
      );
}
