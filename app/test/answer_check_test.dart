import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/utils/answer_check.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';

void main() {
  const options = [
    QuestionOption(key: 'A', text: 'three'),
    QuestionOption(key: 'B', text: 'four'),
  ];

  group('mcq', () {
    test('matches by option key', () {
      expect(
        checkAnswer(
          qtype: 'mcq',
          schema: const {'option_keys': ['B']},
          options: options,
          given: 'B',
        ),
        isTrue,
      );
    });

    test('matches by option text (case-insensitive)', () {
      expect(
        checkAnswer(
          qtype: 'mcq',
          schema: const {'option_keys': ['A']},
          options: options,
          given: 'Three',
        ),
        isTrue,
      );
    });

    test('rejects the wrong key', () {
      expect(
        checkAnswer(
          qtype: 'mcq',
          schema: const {'option_keys': ['A']},
          options: options,
          given: 'B',
        ),
        isFalse,
      );
    });
  });

  group('numeric', () {
    test('exact value passes', () {
      expect(
        checkAnswer(
          qtype: 'numeric',
          schema: const {'value': 14, 'tolerance': 0},
          options: const [],
          given: '14',
        ),
        isTrue,
      );
    });

    test('tolerance band respected', () {
      expect(
        checkAnswer(
          qtype: 'numeric',
          schema: const {'value': 14, 'tolerance': 0.5},
          options: const [],
          given: 14.4,
        ),
        isTrue,
      );
      expect(
        checkAnswer(
          qtype: 'numeric',
          schema: const {'value': 14, 'tolerance': 0.5},
          options: const [],
          given: 15.0,
        ),
        isFalse,
      );
    });

    test('unparseable answer fails', () {
      expect(
        checkAnswer(
          qtype: 'numeric',
          schema: const {'value': 14, 'tolerance': 0},
          options: const [],
          given: 'abc',
        ),
        isFalse,
      );
    });
  });

  group('true_false', () {
    test('bool and string forms both work', () {
      expect(
        checkAnswer(
          qtype: 'true_false',
          schema: const {'value': true},
          options: const [],
          given: true,
        ),
        isTrue,
      );
      expect(
        checkAnswer(
          qtype: 'true_false',
          schema: const {'value': false},
          options: const [],
          given: 'false',
        ),
        isTrue,
      );
    });
  });

  test('unknown type and empty schema never pass', () {
    expect(
      checkAnswer(
        qtype: 'essay',
        schema: const {'value': 1},
        options: const [],
        given: '1',
      ),
      isFalse,
    );
    expect(
      checkAnswer(
        qtype: 'mcq',
        schema: const {},
        options: options,
        given: 'A',
      ),
      isFalse,
    );
  });
}
