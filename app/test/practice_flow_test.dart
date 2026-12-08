import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_cubit.dart';
import 'package:mathtricks_app/features/practice/presentation/practice_page.dart';
import 'package:go_router/go_router.dart';
import 'helpers/fakes.dart';

/// Minimal router so context.go works without the full app (D-046).
GoRouter _testRouter({String initial = '/practice/node-1',
    PracticeCubit? cubit}) {
  return GoRouter(
    initialLocation: initial,
    routes: [
      GoRoute(
        path: '/',
        builder: (context, state) =>
            const Scaffold(body: Center(child: Text('HOME'))),
      ),
      GoRoute(
        path: '/node/:nodeId',
        builder: (context, state) =>
            const Scaffold(body: Center(child: Text('NODE'))),
      ),
      GoRoute(
        path: '/practice/:nodeId',
        builder: (context, state) => PracticePage(
          nodeId: state.pathParameters['nodeId'] ?? '',
          cubit: cubit,
        ),
      ),
    ],
  );
}

QuestionModel _mcq(
  String id, {
  String statement = 'Question',
  String? explanation,
}) {
  return QuestionModel(
    id: id,
    nodeId: 'node-1',
    type: 'mcq',
    statement: statement,
    explanation: explanation,
    // B is the correct choice — offline local judging reads this schema.
    answer: const {'option_keys': ['B']},
    options: const [
      QuestionOption(key: 'A', text: 'three'),
      QuestionOption(key: 'B', text: 'four'),
    ],
  );
}

void main() {
  testWidgets('full MCQ run: answer → feedback → finish → result',
      (tester) async {
    final repo = FakePracticeRepository()
      ..questions = [
        _mcq('q1', statement: 'What is 2 + 2?', explanation: '2 + 2 = 4'),
        _mcq('q2', statement: 'What is 3 + 3?'),
      ];
    final cubit = PracticeCubit(repo, nodeId: 'node-1');
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(_testRouter(cubit: cubit)),
    );
    await tester.pumpAndSettle();

    // question 1 visible
    expect(find.text('What is 2 + 2?'), findsOneWidget);
    expect(find.text('Question 1 / 2'), findsOneWidget);

    // pick option B, submit → server says correct
    await tester.tap(find.text('B. four'));
    await tester.pump(); // selection must rebuild to enable Submit
    await tester.tap(find.text('Submit answer'));
    await tester.pumpAndSettle();
    expect(find.text('Correct!'), findsOneWidget);
    expect(find.textContaining('2 + 2 = 4'), findsOneWidget);

    // next → question 2
    await tester.tap(find.text('Next question'));
    await tester.pumpAndSettle();
    expect(find.text('Question 2 / 2'), findsOneWidget);
    expect(find.text('What is 3 + 3?'), findsOneWidget);

    // pick A → server says wrong
    await tester.tap(find.text('A. three'));
    await tester.pump(); // selection must rebuild to enable Submit
    await tester.tap(find.text('Submit answer'));
    await tester.pumpAndSettle();
    expect(find.text('Not quite'), findsOneWidget);
    expect(find.text('Finish'), findsOneWidget);

    // finish → summary → complete → result
    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    expect(find.text('All 2 questions answered'), findsOneWidget);

    await tester.tap(find.text('Finish session'));
    await tester.pumpAndSettle();
    expect(find.text('50% accuracy'), findsOneWidget);
    expect(find.text('1 of 2 correct'), findsOneWidget);
    expect(find.text('+20 XP'), findsOneWidget);
    expect(find.text('+5 coins'), findsOneWidget);
    expect(find.textContaining('newbie'), findsOneWidget);

    // done → home stub
    await tester.tap(find.text('Done'));
    await tester.pumpAndSettle();
    expect(find.text('HOME'), findsOneWidget);

    expect(repo.calls, contains('start:node-1'));
    expect(repo.calls, contains('complete:session-1'));
  });

  testWidgets('numeric question submits typed value', (tester) async {
    final repo = FakePracticeRepository()
      ..questions = [
        const QuestionModel(
          id: 'q1',
          nodeId: 'node-1',
          type: 'numeric',
          statement: '7 × 8 = ?',
        ),
        _mcq('q2'),
      ];
    final cubit = PracticeCubit(repo, nodeId: 'node-1');
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(_testRouter(cubit: cubit)),
    );
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField), '56');
    await tester.pump(); // onChanged must rebuild to enable Submit
    await tester.tap(find.text('Submit answer'));
    await tester.pumpAndSettle();

    expect(find.text('Correct!'), findsOneWidget);
    expect(repo.calls, contains('answer:q1:56.0'));
  });

  testWidgets('empty questions → failure view with back navigation',
      (tester) async {
    final repo = FakePracticeRepository()..emptyQuestions = true;
    final cubit = PracticeCubit(repo, nodeId: 'node-1');
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(_testRouter(cubit: cubit)),
    );
    await tester.pumpAndSettle();

    expect(find.textContaining('No questions'), findsOneWidget);
    expect(find.text('Back'), findsOneWidget);
    expect(repo.calls, contains('abandon:session-1'));

    await tester.tap(find.text('Back'));
    await tester.pumpAndSettle();
    expect(find.text('NODE'), findsOneWidget);
  });

  _offlineBannerTests();
}

void _offlineBannerTests() {
  testWidgets('offline run shows the provisional banner', (tester) async {
    final repo = FakePracticeRepository()
      ..failNetwork = true
      ..questions = [
        _mcq('q1', statement: 'Offline question'),
        _mcq('q2'),
      ];
    final cubit = PracticeCubit(repo, nodeId: 'node-1');
    addTearDown(cubit.close);

    await tester.pumpWidget(
      _app(_testRouter(cubit: cubit)),
    );
    await tester.pumpAndSettle();

    expect(
      find.textContaining('Offline — answers are saved locally'),
      findsOneWidget,
    );
    expect(find.text('Offline question'), findsOneWidget);

    // local verdict still works end-to-end
    await tester.tap(find.text('B. four'));
    await tester.pump(); // selection must rebuild to enable Submit
    await tester.tap(find.text('Submit answer'));
    await tester.pumpAndSettle();
    expect(find.text('Correct!'), findsOneWidget);
    expect(
      repo.calls.any((c) => c.startsWith('queue:q1:B:last=false')),
      isTrue,
    );
  });
}

/// go_router 2.5.x exposes delegate + parser (no RouterConfig) — wire
/// MaterialApp.router the way go_router's own example does.
Widget _app(GoRouter router) => MaterialApp.router(routerConfig: router);
