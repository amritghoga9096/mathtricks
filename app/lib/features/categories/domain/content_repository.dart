import 'package:mathtricks_app/features/categories/domain/content_models.dart';

/// Content browsing operations (Phase 6 public API).
abstract interface class ContentRepository {
  Future<List<ContentNodeModel>> fetchTree();

  Future<ContentNodeModel> fetchNode(String nodeId);

  Future<List<QuestionModel>> fetchQuestions(String nodeId);
}
