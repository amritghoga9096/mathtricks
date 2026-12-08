import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/features/categories/domain/content_models.dart';

void main() {
  test('ContentNodeModel parses nested tree payload', () {
    final node = ContentNodeModel.fromJson({
      'id': 'n1',
      'parent_id': null,
      'type': 'category',
      'slug': 'arithmetic',
      'title': 'Arithmetic',
      'description': 'Basics',
      'difficulty': 'beginner',
      'estimated_minutes': 10,
      'display_order': 2,
      'content_version': 3,
      'children': [
        {
          'id': 'n2',
          'parent_id': 'n1',
          'type': 'topic',
          'slug': 'addition',
          'title': 'Addition',
          'children': <dynamic>[],
        },
      ],
    });

    expect(node.id, 'n1');
    expect(node.type, 'category');
    expect(node.estimatedMinutes, 10);
    expect(node.contentVersion, 3);
    expect(node.children, hasLength(1));
    expect(node.children.first.title, 'Addition');
    expect(node.children.first.parentId, 'n1');
  });

  test('QuestionModel parses mcq options and nullable fields', () {
    final question = QuestionModel.fromJson({
      'id': 'q1',
      'node_id': 'n2',
      'type': 'mcq',
      'statement': 'What is 2 + 2?',
      'answer': {'option_keys': ['B']},
      'options': [
        {'key': 'A', 'text': '3'},
        {'key': 'B', 'text': '4'},
      ],
      'explanation': '2 + 2 = 4',
      'hint': 'Count on fingers',
      'difficulty': 'beginner',
      'time_limit_seconds': 30,
      'marks': 2,
      'content_version': 1,
      'language': 'en',
    });

    expect(question.type, 'mcq');
    expect(question.options, hasLength(2));
    expect(question.options.first.key, 'A');
    expect(question.explanation, '2 + 2 = 4');
    expect(question.timeLimitSeconds, 30);
    expect(question.marks, 2);
  });

  test('QuestionModel tolerates missing optionals', () {
    final question = QuestionModel.fromJson({
      'id': 'q2',
      'node_id': 'n2',
      'type': 'numeric',
      'statement': '7 × 8?',
    });

    expect(question.options, isEmpty);
    expect(question.explanation, isNull);
    expect(question.marks, 1);
    expect(question.contentVersion, 1);
  });
}
