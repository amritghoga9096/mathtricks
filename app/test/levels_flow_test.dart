import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/events/tenant_change_bus.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/core/sync/sync_engine.dart';
import 'package:mathtricks_app/core/sync/sync_transport.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/levels/level_session_page.dart';
import 'package:mathtricks_app/features/levels/levels_page.dart';
import 'helpers/fakes.dart';

/// Scripted HTTP for the levels flow — answers by path, no network.
class _LevelsAdapter implements HttpClientAdapter {
  /// When false, every request fails like a dead network.
  bool online = true;

  /// GET /progress/levels body (a JSON list).
  List<Map<String, dynamic>> levels = const [];

  /// When set, POST /sessions answers with this status + body.
  (int, Map<String, dynamic>)? sessionError;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    if (!online) {
      throw DioException.connectionError(
        requestOptions: options,
        reason: 'offline',
      );
    }
    final path = options.uri.path;
    if (sessionError != null && path.endsWith('/progress/sessions')) {
      final (status, body) = sessionError!;
      return ResponseBody.fromString(
        jsonEncode(body),
        status,
        headers: {
          Headers.contentTypeHeader: [Headers.jsonContentType],
        },
      );
    }
    if (path.endsWith('/progress/levels')) {
      return ResponseBody.fromString(
        jsonEncode(levels),
        200,
        headers: {
          Headers.contentTypeHeader: [Headers.jsonContentType],
        },
      );
    }
    return ResponseBody.fromString('{}', 200, headers: {
      Headers.contentTypeHeader: [Headers.jsonContentType],
    });
  }

  @override
  void close({bool force = false}) {}
}

/// No keystores in widget tests — the real TokenStorage talks to a
/// platform channel that never answers, which hangs the whole request
/// chain (the same trap content_cache_tenant_test dodges).
class _FakeTokenStorage implements TokenStorage {
  @override
  Future<String?> readActiveOrg() async => null;

  @override
  Future<void> saveActiveOrg(String? organizationId) async {}

  @override
  Future<String?> readAccess() async => null;

  @override
  Future<String?> readRefresh() async => null;

  @override
  Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {}

  @override
  Future<void> clear() async {}
}

Map<String, dynamic> _level({
  required String id,
  required String name,
  bool unlocked = true,
  bool completed = false,
  int questions = 3,
  int xp = 20,
  int coins = 5,
}) =>
    {
      'id': id,
      'node_id': 'node-1',
      'name': name,
      'description': 'A test level',
      'display_order': 0,
      'question_count': questions,
      'xp_reward': xp,
      'coin_reward': coins,
      'unlock_rule': {'mode': 'always'},
      'unlocked': unlocked,
      'completed': completed,
      'attempts_count': 0,
      'best_score': 0,
      'best_accuracy_pct': 0,
    };

Widget _app(_LevelsAdapter http, Widget child) {
  final api = ApiClient(
    baseUrl: 'http://test.local',
    storage: _FakeTokenStorage(),
  );
  api.dio.httpClientAdapter = http;
  final db = AppDatabase(NativeDatabase.memory());
  return MaterialApp(
    home: AppScope(
      api: api,
      db: db,
      tokens: _FakeTokenStorage(),
      auth: AuthCubit(FakeAuthRepository()),
      engine: SyncEngine(
        db: db,
        transport: ApiSyncTransport(api: api),
        storage: _FakeTokenStorage(),
      ),
      content: FakeContentRepository(),
      practice: FakePracticeRepository(),
      rewards: FakeRewardsRepository(),
      tenantChanges: TenantChangeBus(),
      child: child,
    ),
  );
}

void main() {
  testWidgets('levels load failure shows a retryable error state',
      (tester) async {
    final http = _LevelsAdapter()..online = false;
    await tester.pumpWidget(_app(http, const LevelsPage()));
    await tester.pumpAndSettle();

    expect(find.text('Could not load levels. Check your connection.'),
        findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);
  });

  testWidgets('empty list shows the no-levels-yet state', (tester) async {
    final http = _LevelsAdapter();
    await tester.pumpWidget(_app(http, const LevelsPage()));
    await tester.pumpAndSettle();

    expect(find.text('No levels published yet'), findsOneWidget);
  });

  testWidgets('unlocked levels render Start; locked ones offer the ad unlock',
      (tester) async {
    final http = _LevelsAdapter()
      ..levels = [
        _level(id: 'lv-open', name: 'Open Level'),
        // distinct rewards so each row's chip text is unique
        _level(
          id: 'lv-lock',
          name: 'Locked Level',
          unlocked: false,
          questions: 8,
          xp: 45,
          coins: 15,
        ),
      ];
    await tester.pumpWidget(_app(http, const LevelsPage()));
    await tester.pumpAndSettle();

    expect(find.text('Open Level'), findsOneWidget);
    expect(find.text('Locked Level'), findsOneWidget);
    expect(find.text('Start'), findsOneWidget);
    expect(find.text('Watch ad to unlock'), findsOneWidget);
    // reward chips come from the level payload — one per row
    expect(find.text('+20 XP'), findsOneWidget);
    expect(find.text('+45 XP'), findsOneWidget);
  });

  testWidgets('a locked level start surfaces the server refusal',
      (tester) async {
    final http = _LevelsAdapter()
      ..sessionError = (
        403,
        {
          'error': {
            'code': 'level_locked',
            'message': 'This level is locked',
          },
        },
      );
    await tester.pumpWidget(
      _app(http, const LevelSessionPage(levelId: 'lv-lock')),
    );
    await tester.pumpAndSettle();

    expect(find.textContaining('unlock this one'), findsOneWidget);
    expect(find.text('Back to levels'), findsOneWidget);
  });
}
