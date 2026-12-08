import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/practice/domain/practice_models.dart';

enum PracticePhase {
  /// Starting session + loading questions.
  loading,

  /// Answering the current question.
  answering,

  /// Server verdict shown for the current question.
  feedback,

  /// All questions answered — Finish button.
  readyToComplete,

  /// Outcome screen (scores, rewards, badges).
  result,

  failure,
}

class PracticeState {
  const PracticeState({
    required this.phase,
    this.session,
    this.questions = const [],
    this.currentIndex = 0,
    this.verdicts = const {},
    this.currentVerdict,
    this.outcome,
    this.error,
    this.offline = false,
  });

  const PracticeState.loading() : this(phase: PracticePhase.loading);

  final PracticePhase phase;
  final PracticeSessionModel? session;
  final List<QuestionModel> questions;
  final int currentIndex;

  /// questionId → server verdict (order + score tracked server-side).
  final Map<String, AnswerVerdict> verdicts;
  final AnswerVerdict? currentVerdict;
  final SessionOutcome? outcome;
  final String? error;

  /// True when the run is local/provisional (queued for sync).
  final bool offline;

  QuestionModel? get currentQuestion => currentIndex < questions.length
      ? questions[currentIndex]
      : null;

  bool get isFirst => currentIndex == 0;
  bool get isLast => currentIndex >= questions.length - 1;

  PracticeState copyWith({
    PracticePhase? phase,
    PracticeSessionModel? session,
    List<QuestionModel>? questions,
    int? currentIndex,
    Map<String, AnswerVerdict>? verdicts,
    AnswerVerdict? currentVerdict,
    SessionOutcome? outcome,
    String? error,
    bool? offline,
    bool clearVerdict = false,
    bool clearError = false,
  }) {
    return PracticeState(
      phase: phase ?? this.phase,
      session: session ?? this.session,
      questions: questions ?? this.questions,
      currentIndex: currentIndex ?? this.currentIndex,
      verdicts: verdicts ?? this.verdicts,
      currentVerdict:
          clearVerdict ? null : (currentVerdict ?? this.currentVerdict),
      outcome: outcome ?? this.outcome,
      error: clearError ? null : (error ?? this.error),
      offline: offline ?? this.offline,
    );
  }
}
