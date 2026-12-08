import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_cubit.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_state.dart';
import 'helpers/fakes.dart';

QuestionModel _mcq(String id) {
  return QuestionModel(
    id: id,
    nodeId: 'node-1',
    type: 'mcq',
    statement: 'Question $id',
    options: const [
      QuestionOption(key: 'A', text: 'three'),
      QuestionOption(key: 'B', text: 'four'),
    ],
    answer: const {'option_keys': ['B']},
  );
}

void main() {
  late FakePracticeRepository repo;
  late PracticeCubit cubit;

  setUp(() {
    repo = FakePracticeRepository()
      ..questions = [_mcq('q1'), _mcq('q2')];
    cubit = PracticeCubit(repo, nodeId: 'node-1');
  });

  tearDown(() => cubit.close());

  test('network failure at start → offline run from cache', () async {
    repo.failNetwork = true;
    await cubit.begin();
    expect(cubit.state.phase, PracticePhase.answering);
    expect(cubit.state.offline, isTrue);
    expect(cubit.state.questions, hasLength(2));
    expect(repo.calls, contains('startOffline:node-1'));
  });

  test('offline cache miss → honest failure', () async {
    repo.failNetwork = true;
    repo.emptyQuestions = true;
    await cubit.begin();
    expect(cubit.state.phase, PracticePhase.failure);
    expect(cubit.state.error, contains('not downloaded'));
  });

  test('offline answers get local verdicts and queue ATTEMPT events',
      () async {
    repo.failNetwork = true;
    await cubit.begin();

    // q1 schema says B → local verdict correct
    await cubit.submitAnswer('B');
    expect(cubit.state.phase, PracticePhase.feedback);
    expect(cubit.state.currentVerdict?.isCorrect, isTrue);
    expect(
      repo.calls.any((c) => c.startsWith('queue:q1:B:last=false')),
      isTrue,
    );

    cubit.next();
    // q2 last answer → complete flag true
    await cubit.submitAnswer('A');
    expect(cubit.state.currentVerdict?.isCorrect, isFalse);
    expect(
      repo.calls.any((c) => c.startsWith('queue:q2:A:last=true')),
      isTrue,
    );

    cubit.next();
    expect(cubit.state.phase, PracticePhase.readyToComplete);
  });

  test('offline finish → provisional result (no fake XP/badges)',
      () async {
    repo.failNetwork = true;
    await cubit.begin();
    await cubit.submitAnswer('B');
    cubit.next();
    await cubit.submitAnswer('A');
    cubit.next();

    await cubit.complete();
    expect(cubit.state.phase, PracticePhase.result);
    expect(cubit.state.offline, isTrue);

    final outcome = cubit.state.outcome!;
    expect(outcome.xpAwarded, 0);
    expect(outcome.coinAwarded, 0);
    expect(outcome.newBadges, isEmpty);
    expect(outcome.accuracy, 50);
    expect(repo.calls.any((c) => c.startsWith('finish:session-1')), isTrue);
  });

  test('leaving an offline run abandons locally (no server call)',
      () async {
    repo.failNetwork = true;
    await cubit.begin();
    await cubit.abandon();
    expect(repo.calls, contains('abandonOffline:session-1'));
    expect(
      repo.calls.any((c) => c == 'abandon:session-1'),
      isFalse,
    );
  });

  test('online run unaffected by offline machinery', () async {
    await cubit.begin();
    expect(cubit.state.offline, isFalse);
    await cubit.submitAnswer('B');
    expect(repo.calls.any((c) => c.startsWith('answer:')), isTrue);
    expect(
      repo.calls.any((c) => c.startsWith('queue:')),
      isFalse,
    );
  });
}
