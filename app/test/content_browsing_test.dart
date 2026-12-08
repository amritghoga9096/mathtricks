import 'package:flutter_test/flutter_test.dart';

import 'package:mathtricks_app/core/errors/app_exception.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/categories/presentation/content_tree_cubit.dart';
import 'package:mathtricks_app/features/categories/presentation/node_cubit.dart';
import 'helpers/fakes.dart';

void main() {
  group('ContentTreeCubit', () {
    test('load success → ready with roots', () async {
      final repo = FakeContentRepository()
        ..tree = [
          const ContentNodeModel(
            id: 'n1',
            type: 'category',
            slug: 'cat',
            title: 'Arithmetic',
          ),
        ];
      final cubit = ContentTreeCubit(repo);
      addTearDown(cubit.close);

      await cubit.load();
      expect(cubit.state.status, BrowseStatus.ready);
      expect(cubit.state.roots.single.title, 'Arithmetic');
      expect(cubit.state.error, isNull);
    });

    test('load failure → failure with server message', () async {
      final repo = FakeContentRepository()
        ..nextError = const AppException(
          'unauthorized',
          'Invalid credentials',
          statusCode: 401,
        );
      final cubit = ContentTreeCubit(repo);
      addTearDown(cubit.close);

      await cubit.load();
      expect(cubit.state.status, BrowseStatus.failure);
      expect(cubit.state.error, 'Invalid credentials');
    });

    test('retry after failure recovers', () async {
      final repo = FakeContentRepository()
        ..nextError = const AppException('network', 'Offline');
      final cubit = ContentTreeCubit(repo);
      addTearDown(cubit.close);

      await cubit.load();
      expect(cubit.state.status, BrowseStatus.failure);

      await cubit.load(); // error was consumed — succeeds now
      expect(cubit.state.status, BrowseStatus.ready);
      expect(cubit.state.error, isNull);
    });
  });

  group('NodeCubit', () {
    test('load success → ready with node', () async {
      final repo = FakeContentRepository()
        ..node = const ContentNodeModel(
          id: 'node-9',
          type: 'topic',
          slug: 'fractions',
          title: 'Fractions',
          description: 'Parts of a whole',
        );
      final cubit = NodeCubit(repo, 'node-9');
      addTearDown(cubit.close);

      await cubit.load();
      expect(cubit.state.status, NodeStatus.ready);
      expect(cubit.state.node?.title, 'Fractions');
    });

    test('load failure → failure', () async {
      final repo = FakeContentRepository()
        ..nextError = const AppException('not_found', 'Node not found',
            statusCode: 404);
      final cubit = NodeCubit(repo, 'missing');
      addTearDown(cubit.close);

      await cubit.load();
      expect(cubit.state.status, NodeStatus.failure);
      expect(cubit.state.error, 'Node not found');
    });
  });
}
