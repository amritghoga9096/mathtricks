import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/practice/domain/practice_models.dart';

/// Practice loop operations (Phase 7 contracts + Phase 6 questions).
abstract interface class PracticeRepository {
  /// POST /progress/sessions {mode: free, node_id} — 201 session.
  Future<PracticeSessionModel> startFree(String nodeId);

  /// GET /math/nodes/{id}/questions — the question set to show.
  Future<List<QuestionModel>> loadQuestions(String nodeId);

  /// POST /progress/sessions/{id}/answer (server judges correctness).
  Future<AnswerVerdict> submitAnswer({
    required String sessionId,
    required String questionId,
    required dynamic answer,
    required int timeSpentMs,
  });

  /// POST /progress/sessions/{id}/complete → outcome + balances.
  Future<SessionOutcome> complete(String sessionId);

  /// POST /progress/sessions/{id}/abandon (frees the active slot).
  Future<void> abandon(String sessionId);

  // --- offline (D-047): local session + queued ATTEMPT events ---

  /// Local provisional session (client uuid) + cache-served questions.
  Future<(PracticeSessionModel, List<QuestionModel>)> startOffline(
    String nodeId,
  );

  /// Queue one ATTEMPT event (complete flag on the last answer) and
  /// refresh the local session counters.
  Future<void> queueAttempt({
    required String sessionId,
    required String nodeId,
    required String questionId,
    required dynamic answer,
    required bool isLast,
    required int answered,
    required int correct,
  });

  /// Mark the local session completed → provisional until drained.
  Future<PracticeSessionModel> finishOffline(
    String sessionId, {
    required int answered,
    required int correct,
  });

  /// Drop a local session and its queued events (leave-while-offline).
  Future<void> abandonOffline(String sessionId);
}
