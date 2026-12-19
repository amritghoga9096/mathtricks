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
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/home/presentation/home_page.dart';
import 'helpers/fakes.dart';

/// Fails instantly — banner/premium calls in the home tree must never
/// reach a real socket from a widget test.
class _OfflineAdapter implements HttpClientAdapter {
  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    throw DioException.connectionError(
      requestOptions: options,
      reason: 'offline',
    );
  }

  @override
  void close({bool force = false}) {}
}

/// No keystores in widget tests — the real TokenStorage hangs the request
/// chain (the D-169 levels-test lesson).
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

Widget _app({required FakeContentRepository content}) {
  final api = ApiClient(
    baseUrl: 'http://test.local',
    storage: _FakeTokenStorage(),
  );
  api.dio.httpClientAdapter = _OfflineAdapter();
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
      content: content,
      practice: FakePracticeRepository(),
      rewards: FakeRewardsRepository(),
      tenantChanges: TenantChangeBus(),
      child: const HomePage(),
    ),
  );
}

ContentNodeModel _subject(
  String id,
  String title, {
  int count = 0,
  String? description,
}) =>
    ContentNodeModel(
      id: id,
      type: 'category',
      slug: title.toLowerCase(),
      title: title,
      questionCount: count,
      description: description,
    );

void main() {
  testWidgets('renders the quiz hub with subject cards and counts',
      (tester) async {
    final content = FakeContentRepository()
      ..tree = [
        _subject('n-1', 'Quantitative Aptitude', count: 120),
        _subject('n-2', 'Reasoning', count: 57),
      ];
    await tester.pumpWidget(_app(content: content));
    await tester.pumpAndSettle();

    expect(find.text('Quiz hub'), findsOneWidget);
    expect(find.text('See all'), findsOneWidget);
    expect(find.text('Quantitative Aptitude'), findsOneWidget);
    expect(find.text('120 questions'), findsOneWidget);
    expect(find.text('Reasoning'), findsOneWidget);
    expect(find.text('57 questions'), findsOneWidget);
    // the hub replaced the browse card
    expect(find.text('Browse content'), findsNothing);
    // pinned header strings stay put
    expect(find.text('Offline-first math practice'), findsOneWidget);
  });

  testWidgets('tree failure falls back to the browse card',
      (tester) async {
    final content = FakeContentRepository()..nextError = StateError('down');
    await tester.pumpWidget(_app(content: content));
    await tester.pumpAndSettle();

    expect(find.text('Browse content'), findsOneWidget);
    expect(find.text('Quiz hub'), findsNothing);
    expect(find.text('Offline-first math practice'), findsOneWidget);
  });
}
