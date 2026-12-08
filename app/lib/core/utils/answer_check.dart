import 'package:mathtricks_app/features/categories/domain/content_models.dart';

/// Local answer judging — mirrors the server `check_answer` engine
/// (progress/validators.py) so offline verdicts match what the server
/// will compute when ATTEMPT events drain (D-046/D-047).
///
/// Schema shapes: choice → {option_keys: [B]} · numeric →
/// {value: 14.0, tolerance: 0.5} · true_false → {value: true}.
bool checkAnswer({
  required String qtype,
  required Map<String, dynamic> schema,
  required List<QuestionOption> options,
  required dynamic given,
}) {
  if (schema.isEmpty) return false;

  if (qtype == 'mcq' || qtype == 'missing_number') {
    final keys = schema['option_keys'];
    if (keys is! List || keys.isEmpty) return false;
    final expected = keys.first;
    if (expected is! String) return false;
    final givenKey = _choiceKey(given, options);
    return givenKey != null && givenKey == expected;
  }

  if (qtype == 'numeric' || qtype == 'calc_challenge') {
    final expected = _asDouble(schema['value']);
    if (expected == null) return false;
    final tolerance = _asDouble(schema['tolerance']) ?? 0.0;
    final actual = _asDouble(given);
    if (actual == null) return false;
    return (actual - expected).abs() <= tolerance;
  }

  if (qtype == 'true_false') {
    final expected = _asBool(schema['value']);
    final actual = _asBool(given);
    if (expected == null || actual == null) return false;
    return actual == expected;
  }

  return false;
}

/// Accepts an option key ("B") or the option's text, case-insensitive.
String? _choiceKey(dynamic given, List<QuestionOption> options) {
  if (given is! String || given.isEmpty) return null;
  final direct = given.trim().toLowerCase();
  for (final option in options) {
    if (option.key.trim().toLowerCase() == direct) return option.key;
  }
  for (final option in options) {
    if (option.text.trim().toLowerCase() == direct) return option.key;
  }
  return null;
}

double? _asDouble(dynamic value) {
  if (value is num) return value.toDouble();
  if (value is String) return double.tryParse(value.trim());
  return null;
}

bool? _asBool(dynamic value) {
  if (value is bool) return value;
  if (value is String) {
    final v = value.trim().toLowerCase();
    if (v == 'true') return true;
    if (v == 'false') return false;
  }
  return null;
}
