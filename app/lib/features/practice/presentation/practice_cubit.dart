import 'package:flutter_bloc/flutter_bloc.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/core/utils/answer_check.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/practice/domain/practice_models.dart';
import 'package:mathtricks_app/features/practice/domain/practice_repository.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_state.dart';

/// Drives one free-practice run: start → answer → feedback → complete
/// → result (Phase 7 contracts; server judges everything).
class PracticeCubit extends Cubit<PracticeState> {
  PracticeCubit(this._repository, {required this.nodeId})
      : super(const PracticeState.loading());

  final PracticeRepository _repository;
  final String nodeId;

  bool _recoveredSlot = false;

  /// Started once per page entry.
  Future<void> begin() async {
    emit(const PracticeState.loading());
    try {
      final session = await _repository.startFree(nodeId);
      await _ensureQuestions(session);
    } on AppException catch (error) {
      if (error.code == 'network') {
        await _beginOffline();
        return;
      }
      // A crashed previous run can hold the one-active-session slot —
      // free it (abandon records no progress) and retry EXACTLY once.
      if (error.code == 'session_in_progress' && !_recoveredSlot) {
        final details = error.details;
        final existing = details is Map ? details['session_id'] : null;
        if (existing is String && existing.isNotEmpty) {
          try {
            _recoveredSlot = true;
            await _repository.abandon(existing);
            await begin();
            return;
          } catch (_) {
            // fall through to failure below
          }
        }
      }
      emit(PracticeState(
        phase: PracticePhase.failure,
        error: error.message,
      ));
    } catch (_) {
      emit(const PracticeState(
        phase: PracticePhase.failure,
        error: 'Could not start practice. Check your connection.',
      ));
    }
  }

  /// Offline start: local session + cache-served questions (D-047).
  Future<void> _beginOffline() async {
    try {
      final (session, questions) = await _repository.startOffline(nodeId);
      if (questions.isEmpty) {
        emit(const PracticeState(
          phase: PracticePhase.failure,
          error: 'No questions available for this topic yet.',
        ));
        return;
      }
      emit(PracticeState(
        phase: PracticePhase.answering,
        session: session,
        questions: questions,
        offline: true,
      ));
    } on AppException catch (error) {
      emit(PracticeState(
        phase: PracticePhase.failure,
        error: error.message,
      ));
    } catch (_) {
      emit(const PracticeState(
        phase: PracticePhase.failure,
        error: 'Could not start offline practice.',
      ));
    }
  }

  Future<void> _ensureQuestions(PracticeSessionModel session) async {
    final questions = await _repository.loadQuestions(nodeId);
    if (questions.isEmpty) {
      await _safeAbandon(session.id);
      emit(const PracticeState(
        phase: PracticePhase.failure,
        error: 'No questions available for this topic yet.',
      ));
      return;
    }
    if (session.totalQuestions != questions.length) {
      // Free sessions span the whole subtree; the per-node endpoint
      // only returns direct questions — refuse rather than deadlock
      // on completion (known limitation, documented).
      await _safeAbandon(session.id);
      emit(const PracticeState(
        phase: PracticePhase.failure,
        error: 'This topic\'s layout is not supported for practice yet.',
      ));
      return;
    }
    emit(PracticeState(
      phase: PracticePhase.answering,
      session: session,
      questions: questions,
    ));
  }

  Future<void> _safeAbandon(String sessionId) async {
    try {
      await _repository.abandon(sessionId);
    } catch (_) {
      // best-effort — the slot is freed by the next abandon/complete
    }
  }

  /// [answer] shape per type: option key ("B") · number · true/false.
  Future<void> submitAnswer(dynamic answer) async {
    final question = state.currentQuestion;
    final session = state.session;
    if (question == null || session == null) return;
    if (state.phase != PracticePhase.answering) return;

    if (state.offline) {
      await _submitOffline(question, answer);
      return;
    }

    emit(state.copyWith(phase: PracticePhase.loading));
    try {
      final verdict = await _repository.submitAnswer(
        sessionId: session.id,
        questionId: question.id,
        answer: answer,
        timeSpentMs: 0,
      );
      final verdicts = Map<String, AnswerVerdict>.from(state.verdicts)
        ..[question.id] = verdict;
      emit(state.copyWith(
        phase: PracticePhase.feedback,
        verdicts: verdicts,
        currentVerdict: verdict,
      ));
    } on AppException catch (error) {
      emit(state.copyWith(
        phase: PracticePhase.answering,
        error: error.message,
        clearVerdict: true,
      ));
    } catch (_) {
      emit(state.copyWith(
        phase: PracticePhase.answering,
        error: 'Could not submit the answer.',
        clearVerdict: true,
      ));
    }
  }

  /// Advance after feedback; last question → readyToComplete.
  void next() {
    if (state.phase != PracticePhase.feedback) return;
    if (state.isLast) {
      emit(state.copyWith(
        phase: PracticePhase.readyToComplete,
        clearVerdict: true,
      ));
      return;
    }
    emit(state.copyWith(
      phase: PracticePhase.answering,
      currentIndex: state.currentIndex + 1,
      clearVerdict: true,
      clearError: true,
    ));
  }

  /// Offline answer: local verdict (mirror of the server engine) +
  /// ATTEMPT event queued for the next drain (D-047).
  Future<void> _submitOffline(QuestionModel question, dynamic answer) async {
    final isCorrect = checkAnswer(
      qtype: question.type,
      schema: question.answer,
      options: question.options,
      given: answer,
    );
    final verdict = AnswerVerdict(isCorrect: isCorrect, duplicate: false);
    final verdicts = Map<String, AnswerVerdict>.from(state.verdicts)
      ..[question.id] = verdict;
    final answered = verdicts.length;
    final correct =
        verdicts.values.where((v) => v.isCorrect).length;

    try {
      await _repository.queueAttempt(
        sessionId: state.session!.id,
        nodeId: nodeId,
        questionId: question.id,
        answer: answer,
        isLast: state.isLast,
        answered: answered,
        correct: correct,
      );
    } catch (_) {
      // local queue failure is exceptional — surface but keep going
      emit(state.copyWith(
        phase: PracticePhase.feedback,
        verdicts: verdicts,
        currentVerdict: verdict,
        error: 'Could not queue this answer locally.',
      ));
      return;
    }
    emit(state.copyWith(
      phase: PracticePhase.feedback,
      verdicts: verdicts,
      currentVerdict: verdict,
      clearError: true,
    ));
  }

  Future<void> complete() async {
    final session = state.session;
    if (session == null || state.phase != PracticePhase.readyToComplete) {
      return;
    }
    emit(state.copyWith(phase: PracticePhase.loading, clearError: true));

    if (state.offline) {
      await _completeOffline(session);
      return;
    }
    try {
      final outcome = await _repository.complete(session.id);
      emit(state.copyWith(
        phase: PracticePhase.result,
        outcome: outcome,
        session: outcome.session,
      ));
    } on AppException catch (error) {
      emit(state.copyWith(
        phase: PracticePhase.readyToComplete,
        error: error.message,
      ));
    } catch (_) {
      emit(state.copyWith(
        phase: PracticePhase.readyToComplete,
        error: 'Could not finish the session.',
      ));
    }
  }

  /// Offline finish → provisional outcome (no fake XP/badges — D-048).
  Future<void> _completeOffline(PracticeSessionModel session) async {
    try {
      final answered = state.verdicts.length;
      final correct =
          state.verdicts.values.where((v) => v.isCorrect).length;
      final finished = await _repository.finishOffline(
        session.id,
        answered: answered,
        correct: correct,
      );
      emit(state.copyWith(
        phase: PracticePhase.result,
        session: finished,
        outcome: SessionOutcome(
          session: finished,
          xpAwarded: 0,
          coinAwarded: 0,
          newBadges: const [],
        ),
        offline: true,
      ));
    } catch (_) {
      emit(state.copyWith(
        phase: PracticePhase.readyToComplete,
        error: 'Could not save the session locally.',
      ));
    }
  }

  /// Abandon from the failure/answering screen (frees the slot).
  Future<void> abandon() async {
    final session = state.session;
    if (session == null) return;
    try {
      if (state.offline) {
        await _repository.abandonOffline(session.id);
      } else {
        await _repository.abandon(session.id);
      }
    } catch (_) {
      // best-effort
    }
  }
}
