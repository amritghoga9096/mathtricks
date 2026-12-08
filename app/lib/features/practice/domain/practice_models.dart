/// Practice session models — mirror Phase 7 payloads.
class PracticeSessionModel {
  const PracticeSessionModel({
    required this.id,
    required this.mode,
    required this.status,
    required this.totalQuestions,
    required this.answered,
    required this.correctCount,
    required this.score,
    this.levelId,
    this.nodeId,
    this.startedAt,
    this.endedAt,
    this.durationMs,
  });

  final String id;
  final String mode; // level | free
  final String? levelId;
  final String? nodeId;
  final String status; // in_progress | completed | abandoned
  final int totalQuestions;
  final int answered;
  final int correctCount;
  final int score;
  final String? startedAt;
  final String? endedAt;
  final int? durationMs;

  factory PracticeSessionModel.fromJson(Map<String, dynamic> json) {
    return PracticeSessionModel(
      id: json['id'] as String,
      mode: json['mode'] as String? ?? 'free',
      levelId: json['level_id'] as String?,
      nodeId: json['node_id'] as String?,
      status: json['status'] as String? ?? 'in_progress',
      totalQuestions: (json['total_questions'] as num?)?.toInt() ?? 0,
      answered: (json['answered'] as num?)?.toInt() ?? 0,
      correctCount: (json['correct_count'] as num?)?.toInt() ?? 0,
      score: (json['score'] as num?)?.toInt() ?? 0,
      startedAt: json['started_at'] as String?,
      endedAt: json['ended_at'] as String?,
      durationMs: (json['duration_ms'] as num?)?.toInt(),
    );
  }
}

/// Server's verdict for one submitted answer (POST …/answer).
class AnswerVerdict {
  const AnswerVerdict({required this.isCorrect, required this.duplicate});

  final bool isCorrect;
  final bool duplicate;

  factory AnswerVerdict.fromJson(Map<String, dynamic> json) {
    final attempt = json['attempt'];
    return AnswerVerdict(
      isCorrect: attempt is Map<String, dynamic>
          ? attempt['is_correct'] as bool? ?? false
          : false,
      duplicate: json['duplicate'] as bool? ?? false,
    );
  }
}

/// Rewards from POST …/complete + balances from GET /me/rewards.
class SessionOutcome {
  const SessionOutcome({
    required this.session,
    required this.xpAwarded,
    required this.coinAwarded,
    required this.newBadges,
    this.xpBalance,
    this.coinBalance,
  });

  final PracticeSessionModel session;
  final int xpAwarded;
  final int coinAwarded;
  final List<String> newBadges;
  final int? xpBalance;
  final int? coinBalance;

  double get accuracy =>
      session.answered == 0
          ? 0
          : 100 * session.correctCount / session.answered;
}
