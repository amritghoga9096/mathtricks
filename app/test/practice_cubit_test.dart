import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_cubit.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_state.dart';
import 'helpers/fakes.dart';

QuestionModel _q(String id, {String type = 'mcq'}) {
  return QuestionModel(
    id: id,
    nodeId: 'node-1',
    type: type,
    statement: 'Question $id',
    options: type == 'mcq'
        ? const [
            QuestionOption(key: 'A', text: 'one'),
            QuestionOption(key: 'B', text: 'two'),
          ]
        : const [],
  );
}

void main() {
  late FakePracticeRepository repo;
  late PracticeCubit cubit;

  setUp(() {
    repo = FakePracticeRepository()
      ..questions = [_q('q1'), _q('q2')];
    cubit = PracticeCubit(repo, nodeId: 'node-1');
  });

  tearDown(() => cubit.close());

  test('begin: start + questions → answering', () async {
    await cubit.begin();
    expect(cubit.state.phase, PracticePhase.answering);
    expect(cubit.state.questions, hasLength(2));
    expect(cubit.state.currentIndex, 0);
    expect(repo.calls, contains('start:node-1'));
    expect(repo.calls, contains('questions:node-1'));
  });

  test('begin: active-slot409 → abandon stale session → retry once',
      () async {
    repo.failWithActiveSession = true;
    await cubit.begin();
    expect(cubit.state.phase, PracticePhase.answering);
    expect(repo.calls, contains('abandon:stale-session'));
    expect(
      repo.calls.where((c) => c.startsWith('start:')).length,
      2, // initial attempt + single retry
    );
  });

  test('begin: no questions → failure + session abandoned', () async {
    repo.emptyQuestions = true;
    await cubit.begin();
    expect(cubit.state.phase, PracticePhase.failure);
    expect(cubit.state.error, contains('No questions'));
    expect(repo.calls, contains('abandon:session-1'));
  });

  test('begin: nested-content mismatch → failure (no deadlock)', () async {
    repo.forcedTotalQuestions = 3; // questions list has 2
    await cubit.begin();
    expect(cubit.state.phase, PracticePhase.failure);
    expect(cubit.state.error, contains('not supported'));
    expect(repo.calls, contains('abandon:session-1'));
  });

  test('answer → feedback → next → complete → result', () async {
    await cubit.begin();

    await cubit.submitAnswer('B');
    expect(cubit.state.phase, PracticePhase.feedback);
    expect(cubit.state.currentVerdict?.isCorrect, isTrue);
    expect(cubit.state.verdicts, hasLength(1));

    cubit.next();
    expect(cubit.state.phase, PracticePhase.answering);
    expect(cubit.state.currentIndex, 1);

    await cubit.submitAnswer(true);
    expect(cubit.state.phase, PracticePhase.feedback);
    expect(cubit.state.currentVerdict?.isCorrect, isFalse);

    cubit.next();
    expect(cubit.state.phase, PracticePhase.readyToComplete);
    expect(cubit.state.isLast, isTrue);

    await cubit.complete();
    expect(cubit.state.phase, PracticePhase.result);
    final outcome = cubit.state.outcome!;
    expect(outcome.xpAwarded, 20);
    expect(outcome.coinAwarded, 5);
    expect(outcome.newBadges, ['badge:newbie']);
    expect(outcome.xpBalance, 20);
    expect(outcome.accuracy, 50);
    expect(repo.calls, contains('complete:session-1'));
  });

  test('submit failure returns to answering with the message', () async {
    await cubit.begin();
    repo.answerError = const AppException(
      'server_error',
      'Could not reach the server',
      statusCode: 500,
    );
    await cubit.submitAnswer('A');
    expect(cubit.state.phase, PracticePhase.answering);
    expect(cubit.state.error, 'Could not reach the server');
    expect(cubit.state.verdicts, isEmpty);
    expect(cubit.state.currentVerdict, isNull);
  });

  test('double-complete is ignored after the result', () async {
    await cubit.begin();
    await cubit.submitAnswer('A');
    cubit.next();
    await cubit.submitAnswer('A');
    cubit.next();
    await cubit.complete();
    expect(cubit.state.phase, PracticePhase.result);
    await cubit.complete(); // no-op — phase guard
    expect(cubit.state.phase, PracticePhase.result);
    expect(
      repo.calls.where((c) => c.startsWith('complete:')).length,
      1,
    );
  });
}
