import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/router/app_router.dart';
import 'package:mathtricks_app/app/theme/app_theme.dart';
import 'package:mathtricks_app/app/theme/theme_cubit.dart';
import 'package:mathtricks_app/core/branding/brand.dart';
import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/events/tenant_change_bus.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/notifications/push_service.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/core/sync/sync_engine.dart';
import 'package:mathtricks_app/core/sync/sync_transport.dart';
import 'package:mathtricks_app/features/auth/data/auth_repository_impl.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/categories/data/content_repository_impl.dart';
import 'package:mathtricks_app/features/categories/domain/content_repository.dart';
import 'package:mathtricks_app/features/practice/data/practice_repository_impl.dart';
import 'package:mathtricks_app/features/practice/domain/practice_repository.dart';
import 'package:mathtricks_app/features/rewards/data/rewards_repository_impl.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_repository.dart';
import 'package:drift_flutter/drift_flutter.dart';
import 'package:go_router/go_router.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // Theme mode (D-161) — loaded before the first frame so there is no
  // flash of the wrong scheme.
  final prefs = await SharedPreferences.getInstance();
  final theme = ThemeCubit(prefs);

  // Tokens live in platform secure storage only (OFFLINE_SYNC §2).
  final tokens = TokenStorage();

  final api = ApiClient(
    baseUrl: const String.fromEnvironment(
      'API_BASE_URL',
      defaultValue: 'http://localhost:8000',
    ),
    storage: tokens,
  );

  // Local-first database: Drift over SQLite (D-010).
  // `web:` is mandatory when compiling to the browser — drift_flutter throws
  // "the `web` parameter needs to be set" without it — and is ignored on
  // native platforms. The two URIs are relative to `web/`, which must hold
  // `sqlite3.wasm` and `drift_worker.js` from the drift release matching
  // pubspec.lock (D-160).
  final db = AppDatabase(
    driftDatabase(
      name: 'mathtricks',
      web: DriftWebOptions(
        sqlite3Wasm: Uri.parse('sqlite3.wasm'),
        driftWorker: Uri.parse('drift_worker.js'),
      ),
    ),
  );

  // Auth (Phase 11): repository + cubit + auth-aware router.
  // Phase 17: a switch notifies tenant-scoped pages to re-fetch (D-076).
  final tenantChanges = TenantChangeBus();
  final auth = AuthCubit(
    AuthRepositoryImpl(api: api, storage: tokens),
    onTenantChanged: tenantChanges.notifyChanged,
  );
  final router = buildRouter(auth, prefs: prefs);
  auth.bootstrap(); // resolves the splash guard → /login or /

  // Offline (Phase 13): content cache, sync engine, practice repo.
  // The content cache records the tenant each row was served for (D-113), so
  // content downloaded inside one school is not served inside another.
  final content = ContentRepositoryImpl(api: api, db: db, storage: tokens);
  final engine = SyncEngine(
    db: db,
    transport: ApiSyncTransport(api: api),
    // The engine stamps each queued event with the tenant it was produced in
    // (D-110), so a queue that survives a tenant switch still syncs into the
    // right school.
    storage: tokens,
  );
  final practice = PracticeRepositoryImpl(
    api: api,
    content: content,
    db: db,
    engine: engine,
  );
  final rewards = RewardsRepositoryImpl(api: api);
  engine.loadStatus();
  engine.drain(); // opportunistic first sync (backs off when offline)

  // Push (D-172): register the background isolate handler before the
  // first frame, then permissions + token + listeners. No-op off mobile.
  FirebaseMessaging.onBackgroundMessage(firebaseMessagingBackgroundHandler);
  await PushService.instance.init(router: router);

  // Branding (D-173): cache-first identity from the admin panel; the
  // first frame may show the default, and BrandScope updates it live.
  Brand.instance.bootstrap(api);

  runApp(MathTricksApp(
    theme: theme,
    api: api,
    db: db,
    tokens: tokens,
    auth: auth,
    engine: engine,
    content: content,
    practice: practice,
    rewards: rewards,
    tenantChanges: tenantChanges,
    router: router,
  ));
}

class MathTricksApp extends StatelessWidget {
  const MathTricksApp({
    super.key,
    required this.api,
    required this.db,
    required this.tokens,
    required this.auth,
    required this.engine,
    required this.content,
    required this.practice,
    required this.rewards,
    required this.tenantChanges,
    required this.router,
    required this.theme,
  });

  final ApiClient api;
  final AppDatabase db;
  final TokenStorage tokens;
  final AuthCubit auth;
  final SyncEngine engine;
  final ContentRepository content;
  final PracticeRepository practice;
  final RewardsRepository rewards;

  /// Tenant switch notifications (D-076) — owned by `main()` and handed
  /// down, because the pages that listen live below this widget.
  final TenantChangeBus tenantChanges;

  final GoRouter router;

  /// Theme mode holder (D-161) — scoped above the router so every page,
  /// auth surfaces included, can read and cycle it.
  final ThemeCubit theme;

  @override
  Widget build(BuildContext context) {
    return BrandScope(
      child: AppScope(
      theme: theme,
      api: api,
      db: db,
      tokens: tokens,
      auth: auth,
      engine: engine,
      content: content,
      practice: practice,
      rewards: rewards,
      tenantChanges: tenantChanges,
      // Account pages (reset/verify) are served by the same backend origin.
      publicSiteUrl: const String.fromEnvironment(
        'PUBLIC_SITE_URL',
        defaultValue: 'http://localhost:8000',
      ),
      child: BlocBuilder<ThemeCubit, ThemeMode>(
        bloc: theme,
        builder: (context, themeMode) => MaterialApp.router(
          title: Brand.instance.name,
          debugShowCheckedModeBanner: false,
          theme: AppTheme.light(),
          darkTheme: AppTheme.dark(),
          themeMode: themeMode,
          routerConfig: router,
        ),
      ),
      ),
    );
  }
}
