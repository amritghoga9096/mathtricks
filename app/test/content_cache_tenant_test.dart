import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/features/categories/data/content_repository_impl.dart';

/// Minimal stand-in for the platform keystore — the repository only asks it
/// which tenant the device is acting in (D-113).
class _FakeTokenStorage implements TokenStorage {
  _FakeTokenStorage(this.org);

  String? org;

  @override
  Future<String?> readActiveOrg() async => org;

  @override
  Future<void> saveActiveOrg(String? organizationId) async => org = organizationId;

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
  Future<void> clear() async => org = null;
}

/// Scripted HTTP, so the real repository code runs end to end.
///
/// This matters for the prune test: the bug was in the DELETE the repository
/// issues, so a test that deleted rows itself would only be testing itself.
class _ScriptedAdapter implements HttpClientAdapter {
  /// When false every request fails the way a dead network does.
  bool online = false;

  /// Body returned for a successful GET (a JSON list of questions).
  List<Map<String, dynamic>> questions = const [];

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
    return ResponseBody.fromString(
      jsonEncode(questions),
      200,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  late AppDatabase db;
  late _ScriptedAdapter http;

  setUp(() {
    db = AppDatabase(NativeDatabase.memory());
    http = _ScriptedAdapter();
  });

  tearDown(() async {
    await db.close();
  });

  ContentRepositoryImpl repoFor(String? org) {
    // A real ApiClient with the interceptor stack in place; only the socket is
    // replaced, so the repository's own code is what runs.
    final api = ApiClient(
      baseUrl: 'http://test.local',
      storage: _FakeTokenStorage(org),
    );
    api.dio.httpClientAdapter = http;
    return ContentRepositoryImpl(
      api: api,
      db: db,
      storage: _FakeTokenStorage(org),
    );
  }

  Future<void> seedQuestion({
    required String id,
    required String nodeId,
    required String? org,
  }) async {
    await db.into(db.cachedQuestions).insert(
          CachedQuestionsCompanion.insert(
            id: id,
            nodeId: nodeId,
            payload: '{"id":"$id","node_id":"$nodeId","statement":"Q $id"}',
            organizationId: Value(org),
          ),
        );
  }

  group('D-113 — cached content is scoped to the tenant it came from', () {
    test("school A's cached questions are not served inside school B",
        () async {
      await seedQuestion(id: 'a1', nodeId: 'node-a', org: 'org-A');

      // Offline, in school B. B has nothing cached for this node, so the
      // honest answer is "not downloaded" — not A's questions.
      await expectLater(
        repoFor('org-B').fetchQuestions('node-a'),
        throwsA(isA<AppException>().having((e) => e.code, 'code', 'offline')),
      );
    });

    test('the same cached questions are still served in school A', () async {
      await seedQuestion(id: 'a1', nodeId: 'node-a', org: 'org-A');

      final questions = await repoFor('org-A').fetchQuestions('node-a');
      expect(questions.map((q) => q.id), ['a1']);
    });

    test('platform content carries no tenant and stays visible everywhere',
        () async {
      await seedQuestion(id: 'p1', nodeId: 'node-p', org: null);

      final questions = await repoFor('org-B').fetchQuestions('node-p');
      expect(questions.map((q) => q.id), ['p1']);
    });

    test("an online refresh in B does not prune A's cached rows", () async {
      await seedQuestion(id: 'a1', nodeId: 'node-shared', org: 'org-A');

      // B comes online and refreshes the same node id with an empty list, so
      // the repository's prune step runs — it must stay inside B's tenant.
      http
        ..online = true
        ..questions = [];
      await repoFor('org-B').fetchQuestions('node-shared');

      final remaining = await db.select(db.cachedQuestions).get();
      expect(remaining.map((r) => r.id), ['a1']);
    });

    test('a fetched row is stamped with the tenant that fetched it', () async {
      http
        ..online = true
        ..questions = [
          {'id': 'b1', 'node_id': 'node-shared', 'statement': 'B only'},
        ];

      await repoFor('org-B').fetchQuestions('node-shared');

      final rows = await db.select(db.cachedQuestions).get();
      expect(rows.single.organizationId, 'org-B');

      // And once the device moves to A, that row is no longer served.
      http.online = false;
      await expectLater(
        repoFor('org-A').fetchQuestions('node-shared'),
        throwsA(isA<AppException>().having((e) => e.code, 'code', 'offline')),
      );
    });
  });
}
