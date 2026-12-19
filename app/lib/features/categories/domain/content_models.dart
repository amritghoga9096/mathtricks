/// Content tree models — mirror backend `_node_payload` /
/// `_question_payload` (Phase 6).
class ContentNodeModel {
  const ContentNodeModel({
    required this.id,
    required this.type,
    required this.slug,
    required this.title,
    this.parentId,
    this.description,
    this.difficulty,
    this.estimatedMinutes,
    this.displayOrder = 0,
    this.contentVersion = 1,
    this.questionCount = 0,
    this.children = const [],
  });

  final String id;
  final String? parentId;
  final String type; // category | topic | subtopic
  final String slug;
  final String title;
  final String? description;
  final String? difficulty;
  final int? estimatedMinutes;
  final int displayOrder;
  final int contentVersion;

  /// Published questions under this node's whole subtree (D-174 — the
  /// quiz hub cards show it; roots are the only ones the server fills).
  final int questionCount;

  final List<ContentNodeModel> children;

  factory ContentNodeModel.fromJson(Map<String, dynamic> json) {
    final rawChildren = json['children'];
    return ContentNodeModel(
      id: json['id'] as String,
      parentId: json['parent_id'] as String?,
      type: json['type'] as String? ?? 'topic',
      slug: json['slug'] as String? ?? '',
      title: json['title'] as String? ?? '',
      description: json['description'] as String?,
      difficulty: json['difficulty'] as String?,
      estimatedMinutes: (json['estimated_minutes'] as num?)?.toInt(),
      displayOrder: (json['display_order'] as num?)?.toInt() ?? 0,
      contentVersion: (json['content_version'] as num?)?.toInt() ?? 1,
      questionCount: (json['question_count'] as num?)?.toInt() ?? 0,
      children: rawChildren is List
          ? rawChildren
              .whereType<Map<String, dynamic>>()
              .map(ContentNodeModel.fromJson)
              .toList()
          : const [],
    );
  }
}

/// One option of a choice question: {key: "A", text: "..."}.
class QuestionOption {
  const QuestionOption({required this.key, required this.text});

  final String key;
  final String text;

  factory QuestionOption.fromJson(Map<String, dynamic> json) {
    return QuestionOption(
      key: json['key'] as String? ?? '',
      text: json['text'] as String? ?? '',
    );
  }
}

class QuestionModel {
  const QuestionModel({
    required this.id,
    required this.nodeId,
    required this.type,
    required this.statement,
    this.options = const [],
    this.answer = const {},
    this.explanation,
    this.hint,
    this.imageUrl,
    this.difficulty,
    this.timeLimitSeconds,
    this.marks = 1,
    this.contentVersion = 1,
  });

  final String id;
  final String nodeId;

  /// mcq | numeric | true_false | missing_number | calc_challenge.
  final String type;
  final String statement;
  final List<QuestionOption> options;

  /// Server answer schema — e.g. {option_keys: [B]} ·
  /// {value: 14, tolerance: 0.5} · {value: true}. Used for LOCAL
  /// verdicts while offline (mirrors the server check engine).
  final Map<String, dynamic> answer;
  final String? explanation;
  final String? hint;

  /// Optional visual (diagram/map) served by the API (D-168).
  final String? imageUrl;
  final String? difficulty;
  final int? timeLimitSeconds;
  final int marks;
  final int contentVersion;

  factory QuestionModel.fromJson(Map<String, dynamic> json) {
    final rawOptions = json['options'];
    return QuestionModel(
      id: json['id'] as String,
      nodeId: json['node_id'] as String? ?? '',
      type: json['type'] as String? ?? 'numeric',
      statement: json['statement'] as String? ?? '',
      options: rawOptions is List
          ? rawOptions
              .whereType<Map<String, dynamic>>()
              .map(QuestionOption.fromJson)
              .toList()
          : const [],
      answer: json['answer'] is Map<String, dynamic>
          ? json['answer'] as Map<String, dynamic>
          : const {},
      explanation: json['explanation'] as String?,
      hint: json['hint'] as String?,
      imageUrl: json['image_url'] as String?,
      difficulty: json['difficulty'] as String?,
      timeLimitSeconds: (json['time_limit_seconds'] as num?)?.toInt(),
      marks: (json['marks'] as num?)?.toInt() ?? 1,
      contentVersion: (json['content_version'] as num?)?.toInt() ?? 1,
    );
  }
}
