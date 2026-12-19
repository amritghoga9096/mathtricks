import 'package:material_ui/material_ui.dart';

import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/shell/app_shell.dart';
import 'package:mathtricks_app/core/events/tenant_change_bus.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/features/categories/presentation/content_tree_cubit.dart';
import 'package:mathtricks_app/shared/widgets/skeleton_list.dart';
import 'package:go_router/go_router.dart';

/// Category tree browse (GET /math/tree). [cubit] injectable for tests.
class CategoriesPage extends StatefulWidget {
  const CategoriesPage({super.key, this.cubit});

  final ContentTreeCubit? cubit;

  @override
  State<CategoriesPage> createState() => _CategoriesPageState();
}

class _CategoriesPageState extends State<CategoriesPage> {
  ContentTreeCubit? _owned;
  bool _started = false;

  @override
  void dispose() {
    _tenantBus?.removeListener(_onTenantChanged);
    _owned?.close();
    super.dispose();
  }

  ContentTreeCubit _resolve(BuildContext context) {
    if (widget.cubit != null) return widget.cubit!;
    _owned ??= ContentTreeCubit(AppScope.of(context).content);
    return _owned!;
  }

  TenantChangeBus? _tenantBus;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return; // load exactly once per page entry
    _started = true;
    _resolve(context).load();
    // Content is tenant-scoped (Phase 17): a switch must re-fetch, otherwise
    // the tree keeps showing the previous school's topics (D-076).
    _tenantBus = AppScope.maybeOf(context)?.tenantChanges;
    _tenantBus?.addListener(_onTenantChanged);
  }

  void _onTenantChanged() => _resolve(context).load();

  @override
  Widget build(BuildContext context) {
    final cubit = _resolve(context);
    return BlocBuilder<ContentTreeCubit, ContentTreeState>(
      bloc: cubit,
      builder: (context, state) {
        return Scaffold(
          appBar: AppBar(
            leading: const DrawerMenuButton(),
            title: const Text('Browse content'),
          ),
          body: switch (state.status) {
            BrowseStatus.initial || BrowseStatus.loading =>
              const SkeletonList(),
            BrowseStatus.failure => Center(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(state.error ?? 'Could not load content.'),
                      const SizedBox(height: 12),
                      FilledButton(
                        onPressed: cubit.load,
                        child: const Text('Retry'),
                      ),
                    ],
                  ),
                ),
              ),
            BrowseStatus.ready => RefreshIndicator(
                onRefresh: cubit.load,
                child: ListView(
                  padding: const EdgeInsets.all(8),
                  children: [
                    for (final root in state.roots)
                      _NodeTile(node: root, depth: 0),
                  ],
                ),
              ),
          },
        );
      },
    );
  }
}

class _NodeTile extends StatelessWidget {
  const _NodeTile({required this.node, required this.depth});

  final ContentNodeModel node;
  final int depth;

  @override
  Widget build(BuildContext context) {
    final hasChildren = node.children.isNotEmpty;
    final tile = ListTile(
      contentPadding: EdgeInsets.only(left: 12.0 + depth * 20, right: 12),
      leading: Icon(
        hasChildren
            ? Icons.folder_outlined
            : Icons.calculate_outlined,
      ),
      title: Text(node.title),
      subtitle: node.description == null
          ? null
          : Text(
              node.description!,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => context.go('/node/${node.id}'),
    );
    if (!hasChildren) return tile;
    return Card(
      margin: const EdgeInsets.symmetric(vertical: 4),
      child: Column(
        children: [
          tile,
          for (final child in node.children)
            _NodeTile(node: child, depth: depth + 1),
        ],
      ),
    );
  }
}
