import 'package:flutter/widgets.dart';

import 'package:mathtricks_app/app/theme/theme_cubit.dart';
import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/events/tenant_change_bus.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/core/sync/sync_engine.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/categories/domain/content_repository.dart';
import 'package:mathtricks_app/features/practice/domain/practice_repository.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_repository.dart';

/// Application scope — constructor DI via InheritedWidget (D-039; no
/// get_it/provider). Features read dependencies with `AppScope.of`;
/// `maybeOf` is for widgets that must survive without the scope
/// (e.g. Home in minimal test harnesses).
class AppScope extends InheritedWidget {
  const AppScope({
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
    this.publicSiteUrl = 'http://localhost:8000',
    this.theme,
    required super.child,
  });

  final ApiClient api;
  final AppDatabase db;
  final TokenStorage tokens;
  final AuthCubit auth;
  final SyncEngine engine;
  final ContentRepository content;
  final PracticeRepository practice;
  final RewardsRepository rewards;

  /// Fires when the user switches organization (D-076).
  final TenantChangeBus tenantChanges;

  /// Where the backend serves the account pages the auth emails link to
  /// (Phase 16). Same origin as the API by default.
  final String publicSiteUrl;

  /// Theme mode holder (D-161). Optional so minimal test harnesses can
  /// build the scope — or skip it — without supplying theming.
  final ThemeCubit? theme;

  static AppScope of(BuildContext context) {
    final scope = maybeOf(context);
    assert(scope != null, 'AppScope missing above this context');
    return scope!;
  }

  static AppScope? maybeOf(BuildContext context) {
    return context.dependOnInheritedWidgetOfExactType<AppScope>();
  }

  @override
  bool updateShouldNotify(AppScope oldWidget) =>
      api != oldWidget.api ||
      db != oldWidget.db ||
      tokens != oldWidget.tokens ||
      auth != oldWidget.auth ||
      engine != oldWidget.engine ||
      content != oldWidget.content ||
      practice != oldWidget.practice ||
      rewards != oldWidget.rewards ||
      tenantChanges != oldWidget.tenantChanges ||
      publicSiteUrl != oldWidget.publicSiteUrl;
}
