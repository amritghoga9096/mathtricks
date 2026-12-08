import 'package:drift/drift.dart';
import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/constants/api_paths.dart';
import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/network/api_error.dart';
import 'package:mathtricks_app/core/sync/sync_engine.dart';
import 'package:mathtricks_app/core/utils/uuid.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/categories/domain/content_repository.dart';
import 'package:mathtricks_app/features/practice/domain/practice_models.dart';
import 'package:mathtricks_app/features/practice/domain/practice_repository.dart';

/// Practice repository — online (Phase 7 API) + offline (local session
/// + ATTEMPT events queued for the sync engine — D-047).
class PracticeRepositoryImpl implements PracticeRepository {
  PracticeRepositoryImpl({
    required this.api,
    required this.content,
    required this.db,
    required this.engine,
  });

  final ApiClient api;
  final ContentRepository content;
  final AppDatabase db;
  final SyncEngine engine;

  @override
  Future<PracticeSessionModel> startFree(String nodeId) async {
    final data = await _post(
      ApiPaths.sessions,
      {'mode': 'free', 'node_id': nodeId},
    );
    return PracticeSessionModel.fromJson(data);
  }

  @override
  Future<List<QuestionModel>> loadQuestions(String nodeId) {
    return content.fetchQuestions(nodeId);
  }

  @override
  Future<AnswerVerdict> submitAnswer({
    required String sessionId,
    required String questionId,
    required dynamic answer,
    required int timeSpentMs,
  }) async {
    final data = await _post(
      ApiPaths.sessionAnswer(sessionId),
      {
        'question_id': questionId,
        'answer': answer,
        'time_spent_ms': timeSpentMs,
        'event_id': newUuidV4(), // idempotency key (D-046)
      },
    );
    return AnswerVerdict.fromJson(data);
  }

  @override
  Future<SessionOutcome> complete(String sessionId) async {
    final data = await _post(ApiPaths.sessionComplete(sessionId), {});
    final session = PracticeSessionModel.fromJson(
      data['session'] as Map<String, dynamic>,
    );
    final rewards =
        data['rewards'] as Map<String, dynamic>? ?? const {};
    final badges = data['new_badges'];

    int? xpBalance;
    int? coinBalance;
    try {
      final rewardData = await _get(ApiPaths.rewards);
      xpBalance = (rewardData['xp_balance'] as num?)?.toInt();
      coinBalance = (rewardData['coin_balance'] as num?)?.toInt();
    } on AppException {
      // balances are display-only — outcome still valid without them
    }

    return SessionOutcome(
      session: session,
      xpAwarded: (rewards['xp_awarded'] as num?)?.toInt() ?? 0,
      coinAwarded: (rewards['coin_awarded'] as num?)?.toInt() ?? 0,
      newBadges: badges is List ? badges.cast<String>() : const [],
      xpBalance: xpBalance,
      coinBalance: coinBalance,
    );
  }

  @override
  Future<void> abandon(String sessionId) async {
    await _post(ApiPaths.sessionAbandon(sessionId), {});
  }

  // --- offline (D-047) ----------------------------------------------------

  /// Creates the local provisional session. Throws `offline` when the
  /// questions were never downloaded (cache miss).
  Future<(PracticeSessionModel, List<QuestionModel>)> startOffline(
    String nodeId,
  ) async {
    final questions = await content.fetchQuestions(nodeId); // cache-aware
    final sessionId = newUuidV4(); // becomes the server session id
    await db.into(db.localSessions).insert(
          LocalSessionsCompanion.insert(
            id: sessionId,
            nodeId: nodeId,
            status: const Value('open'),
            totalQuestions: Value(questions.length),
          ),
        );
    final session = PracticeSessionModel(
      id: sessionId,
      mode: 'free',
      nodeId: nodeId,
      status: 'in_progress',
      totalQuestions: questions.length,
      answered: 0,
      correctCount: 0,
      score: 0,
      startedAt: DateTime.now().toUtc().toIso8601String(),
    );
    return (session, questions);
  }

  /// Queues one ATTEMPT event (complete=true on the last answer) and
  /// keeps the local session counters current.
  Future<void> queueAttempt({
    required String sessionId,
    required String nodeId,
    required String questionId,
    required dynamic answer,
    required bool isLast,
    required int answered,
    required int correct,
  }) async {
    await engine.enqueue(
      type: 'ATTEMPT',
      clientTimestamp: DateTime.now().toUtc().toIso8601String(),
      payload: {
        'session': {
          'id': sessionId,
          'mode': 'free',
          'level_id': null,
          'node_id': nodeId,
          'complete': isLast,
        },
        'question_id': questionId,
        'answer_raw': '$answer', // server parses str for all types
        'time_spent_ms': 0,
      },
    );
    await (db.update(db.localSessions)
          ..where((t) => t.id.equals(sessionId)))
        .write(LocalSessionsCompanion(
      answered: Value(answered),
      correctCount: Value(correct),
    ));
  }

  /// Marks the local session completed (provisional until drained).
  Future<PracticeSessionModel> finishOffline(
    String sessionId, {
    required int answered,
    required int correct,
  }) async {
    await (db.update(db.localSessions)
          ..where((t) => t.id.equals(sessionId)))
        .write(const LocalSessionsCompanion(status: Value('completed')));
    final row = await (db.select(db.localSessions)
          ..where((t) => t.id.equals(sessionId))
          ..limit(1))
        .getSingleOrNull();
    return PracticeSessionModel(
      id: sessionId,
      mode: 'free',
      nodeId: row?.nodeId,
      status: 'completed',
      totalQuestions: row?.totalQuestions ?? answered,
      answered: answered,
      correctCount: correct,
      score: correct,
      startedAt: row?.createdAt.toUtc().toIso8601String(),
      endedAt: DateTime.now().toUtc().toIso8601String(),
    );
  }

  /// Abandon path for offline runs (removes local row + queued events).
  Future<void> abandonOffline(String sessionId) async {
    await (db.delete(db.localSessions)
          ..where((t) => t.id.equals(sessionId)))
        .go();
    final queued = await (db.select(db.syncQueue)
          ..where((t) =>
              t.type.equals('ATTEMPT') & t.status.equals('pending')))
        .get();
    for (final row in queued) {
      if (row.payload.contains(sessionId)) {
        await (db.delete(db.syncQueue)
              ..where((t) => t.eventId.equals(row.eventId)))
            .go();
      }
    }
  }

  // --- helpers -----------------------------------------------------------

  Future<Map<String, dynamic>> _post(
    String path,
    Map<String, dynamic> body,
  ) async {
    try {
      final response = await api.dio.post<dynamic>(path, data: body);
      return _asMap(response.data);
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }

  Future<Map<String, dynamic>> _get(String path) async {
    try {
      final response = await api.dio.get<dynamic>(path);
      return _asMap(response.data);
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }

  Map<String, dynamic> _asMap(dynamic data) {
    if (data is! Map<String, dynamic>) {
      throw const AppException('invalid_response', 'Unexpected response');
    }
    return data;
  }
}
