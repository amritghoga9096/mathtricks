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
  int get schemaVersion => 4;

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
          // v2 → v3 (D-110): the tenant an event was produced in.
          //
          // Existing rows get NULL, which means "platform". That is wrong for
          // any queued school event, but the alternative — guessing from the
          // current session — is exactly the bug being fixed. NULL falls back
          // to the request header, i.e. the behaviour those rows already had.
          if (from < 3) {
            await m.addColumn(syncQueue, syncQueue.organizationId);
          }
          // v3 → v4 (D-113): the tenant cached content was served for.
          //
          // Existing rows get NULL (= platform) and stay visible. That is
          // deliberate: it keeps content the user downloaded before this
          // version readable rather than treating it as foreign. The cost is
          // that anything already cached keeps the old sharing behaviour until
          // the app re-fetches it online, which is the one case where a stale
          // NULL is preferable to discarding usable content.
          if (from < 4) {
            await m.addColumn(cachedNodes, cachedNodes.organizationId);
            await m.addColumn(cachedQuestions, cachedQuestions.organizationId);
          }
        },
      );
}
