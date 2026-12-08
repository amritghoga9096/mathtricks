import 'package:flutter_bloc/flutter_bloc.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/categories/domain/content_repository.dart';

enum NodeStatus { initial, loading, ready, failure }

class NodeState {
  const NodeState({
    this.status = NodeStatus.initial,
    this.node,
    this.error,
  });

  final NodeStatus status;
  final ContentNodeModel? node;
  final String? error;

  NodeState copyWith({
    NodeStatus? status,
    ContentNodeModel? node,
    String? error,
    bool clearError = false,
  }) {
    return NodeState(
      status: status ?? this.status,
      node: node ?? this.node,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

/// Loads one node + its children (GET /math/nodes/{id}).
class NodeCubit extends Cubit<NodeState> {
  NodeCubit(this._repository, this.nodeId) : super(const NodeState());

  final ContentRepository _repository;
  final String nodeId;

  Future<void> load() async {
    emit(state.copyWith(status: NodeStatus.loading, clearError: true));
    try {
      final node = await _repository.fetchNode(nodeId);
      emit(state.copyWith(status: NodeStatus.ready, node: node));
    } on AppException catch (error) {
      emit(state.copyWith(status: NodeStatus.failure,
          error: error.message));
    } catch (_) {
      emit(state.copyWith(
        status: NodeStatus.failure,
        error: 'Could not load this topic.',
      ));
    }
  }
}
