import 'package:flutter_bloc/flutter_bloc.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/categories/domain/content_repository.dart';

enum BrowseStatus { initial, loading, ready, failure }

class ContentTreeState {
  const ContentTreeState({
    this.status = BrowseStatus.initial,
    this.roots = const [],
    this.error,
  });

  final BrowseStatus status;
  final List<ContentNodeModel> roots;
  final String? error;

  ContentTreeState copyWith({
    BrowseStatus? status,
    List<ContentNodeModel>? roots,
    String? error,
    bool clearError = false,
  }) {
    return ContentTreeState(
      status: status ?? this.status,
      roots: roots ?? this.roots,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

/// Loads the published category tree (GET /math/tree).
class ContentTreeCubit extends Cubit<ContentTreeState> {
  ContentTreeCubit(this._repository) : super(const ContentTreeState());

  final ContentRepository _repository;

  Future<void> load() async {
    emit(state.copyWith(
      status: BrowseStatus.loading,
      clearError: true,
    ));
    try {
      final roots = await _repository.fetchTree();
      emit(state.copyWith(status: BrowseStatus.ready, roots: roots));
    } on AppException catch (error) {
      emit(state.copyWith(
        status: BrowseStatus.failure,
        error: error.message,
      ));
    } catch (_) {
      emit(state.copyWith(
        status: BrowseStatus.failure,
        error: 'Could not load content.',
      ));
    }
  }
}
