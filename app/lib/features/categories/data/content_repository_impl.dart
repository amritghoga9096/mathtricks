import 'dart:convert';

import 'package:drift/drift.dart';
import 'package:dio/dio.dart';

import 'package:mathtricks_app/core/constants/api_paths.dart';
import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/core/network/api_client.dart';
import 'package:mathtricks_app/core/network/api_error.dart';
import 'package:mathtricks_app/core/storage/token_storage.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/categories/domain/content_repository.dart';

/// Dio-backed content repository with a Drift cache-aside layer
/// (OFFLINE_SYNC_DESIGN §2 content store — D-047):
/// online → fetch + cache; offline → serve cache, else typed
/// `offline` error ("connect once to download").
class ContentRepositoryImpl implements ContentRepository {
  ContentRepositoryImpl({required this.api, required this.db, this.storage});

  final ApiClient api;
  final AppDatabase db;

  /// Source of the tenant a cached row belongs to (D-113). Same reasoning as
  /// D-110's queue: the cache must record where content came from, not assume
  /// it is whatever the device is looking at now. Null = platform content,
  /// which every tenant can see, so it is shared rather than duplicated.
  final TokenStorage? storage;

  Future<String?> _tenant() => storage?.readActiveOrg() ?? Future.value(null);

  @override
  Future<List<ContentNodeModel>> fetchTree() async {
    try {
      final data = await _getList(ApiPaths.mathTree);
      final roots = data
          .whereType<Map<String, dynamic>>()
          .map(ContentNodeModel.fromJson)
          .toList();
      await _cacheNodes(roots);
      return roots;
    } on AppException catch (error) {
      if (error.code != 'network') rethrow;
      return _cachedTree();
    }
  }

  @override
  Future<ContentNodeModel> fetchNode(String nodeId) async {
    try {
      final data = await _get(ApiPaths.mathNode(nodeId));
      await _cacheNode(nodeId, data);
      return ContentNodeModel.fromJson(data);
    } on AppException catch (error) {
      if (error.code != 'network') rethrow;
      final cached = await _cachedNode(nodeId);
      if (cached != null) return cached;
      throw const AppException(
        'offline',
        'You are offline and this topic is not downloaded yet.',
      );
    }
  }

  @override
  Future<List<QuestionModel>> fetchQuestions(String nodeId) async {
    try {
      final data = await _getList(ApiPaths.mathQuestions(nodeId));
      final questions = data
          .whereType<Map<String, dynamic>>()
          .map(QuestionModel.fromJson)
          .toList();
      await _cacheQuestions(nodeId, data, questions);
      return questions;
    } on AppException catch (error) {
      if (error.code != 'network') rethrow;
      final cached = await _cachedQuestions(nodeId);
      if (cached.isNotEmpty) return cached;
      throw const AppException(
        'offline',
        'You are offline and these questions are not downloaded yet.',
      );
    }
  }

  // --- cache --------------------------------------------------------------

  Future<void> _cacheNodes(List<ContentNodeModel> roots) async {
    final org = await _tenant();
    for (final root in roots) {
      await db.into(db.cachedNodes).insert(
            CachedNodesCompanion.insert(
              id: root.id,
              payload: jsonEncode(_nodeToJson(root)),
              organizationId: Value(org),
            ),
            mode: InsertMode.replace,
          );
    }
  }

  Future<void> _cacheNode(String id, Map<String, dynamic> payload) async {
    await db.into(db.cachedNodes).insert(
          CachedNodesCompanion.insert(
            id: id,
            payload: jsonEncode(payload),
            organizationId: Value(await _tenant()),
          ),
          mode: InsertMode.replace,
        );
  }

  /// A row belongs to [org] if it was served for it, or is platform content
  /// (null), which every tenant may see (D-113). Anything cached for a
  /// different school is not served — that is the whole point.
  ///
  /// Typed as drift's `GeneratedColumn<String>` rather than a table-specific
  /// column so the same predicate serves `cachedNodes` and `cachedQuestions`.
  /// (It is nullable in the schema; `isNull()`/`equals()` work on the generated
  /// column itself, which is what the verifier accepted.)
  Expression<bool> _belongs(GeneratedColumn<String> column, String? org) =>
      org == null ? column.isNull() : column.isNull() | column.equals(org);

  /// Delete condition matching [_belongs] exactly: scoped so refreshing one
  /// tenant's node never prunes another tenant's rows.
  Expression<bool> _sameTenant(GeneratedColumn<String> column, String? org) =>
      org == null ? column.isNull() : column.equals(org);

  Future<ContentNodeModel?> _cachedNode(String id) async {
    final org = await _tenant();
    final row = await (db.select(db.cachedNodes)
          ..where((t) => t.id.equals(id) & _belongs(t.organizationId, org))
          ..limit(1))
        .getSingleOrNull();
    if (row == null) return null;
    return ContentNodeModel.fromJson(
      jsonDecode(row.payload) as Map<String, dynamic>,
    );
  }

  Future<List<ContentNodeModel>> _cachedTree() async {
    final org = await _tenant();
    final rows = await (db.select(db.cachedNodes)
          ..where((t) => _belongs(t.organizationId, org)))
        .get();
    final roots = <ContentNodeModel>[];
    for (final row in rows) {
      final payload = jsonDecode(row.payload) as Map<String, dynamic>;
      if (payload['parent_id'] == null) {
        roots.add(ContentNodeModel.fromJson(payload));
      }
    }
    roots.sort((a, b) {
      final byOrder = a.displayOrder.compareTo(b.displayOrder);
      return byOrder != 0 ? byOrder : a.title.compareTo(b.title);
    });
    if (roots.isEmpty) {
      throw const AppException(
        'offline',
        'You are offline and no content is downloaded yet.',
      );
    }
    return roots;
  }

  Future<void> _cacheQuestions(
    String nodeId,
    List<dynamic> data,
    List<QuestionModel> questions,
  ) async {
    final org = await _tenant();
    for (final raw in data) {
      if (raw is! Map<String, dynamic>) continue;
      final model = QuestionModel.fromJson(raw);
      await db.into(db.cachedQuestions).insert(
            CachedQuestionsCompanion.insert(
              id: model.id,
              nodeId: nodeId,
              payload: jsonEncode(raw),
              contentVersion: Value(model.contentVersion),
              organizationId: Value(org),
            ),
            mode: InsertMode.replace,
          );
    }
    // questions removed server-side no longer belong to this node — scoped to
    // this tenant, so refreshing school B does not prune school A's cache
    // (D-113)
    await (db.delete(db.cachedQuestions)
          ..where((t) =>
              t.nodeId.equals(nodeId) &
              _sameTenant(t.organizationId, org) &
              t.id.isNotIn([for (final q in questions) q.id])))
        .go();
  }

  Future<List<QuestionModel>> _cachedQuestions(String nodeId) async {
    final org = await _tenant();
    final rows = await (db.select(db.cachedQuestions)
          ..where((t) => t.nodeId.equals(nodeId) & _belongs(t.organizationId, org))
          ..orderBy([(t) => OrderingTerm.asc(t.fetchedAt)]))
        .get();
    return [
      for (final row in rows)
        QuestionModel.fromJson(
          jsonDecode(row.payload) as Map<String, dynamic>,
        ),
    ];
  }

  Map<String, dynamic> _nodeToJson(ContentNodeModel node) => {
        'id': node.id,
        'parent_id': node.parentId,
        'type': node.type,
        'slug': node.slug,
        'title': node.title,
        'description': node.description,
        'difficulty': node.difficulty,
        'estimated_minutes': node.estimatedMinutes,
        'display_order': node.displayOrder,
        'content_version': node.contentVersion,
        'children': [
          for (final child in node.children) _nodeToJson(child),
        ],
      };

  // --- network ------------------------------------------------------------

  Future<Map<String, dynamic>> _get(String path) async {
    try {
      final response = await api.dio.get<dynamic>(path);
      final data = response.data;
      if (data is! Map<String, dynamic>) {
        throw const AppException('invalid_response', 'Unexpected response');
      }
      return data;
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }

  Future<List<dynamic>> _getList(String path) async {
    try {
      final response = await api.dio.get<dynamic>(path);
      final data = response.data;
      if (data is! List) {
        throw const AppException('invalid_response', 'Unexpected response');
      }
      return data;
    } on DioException catch (error) {
      throw mapApiError(error);
    }
  }
}
