import 'package:material_ui/material_ui.dart';

import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/features/categories/presentation/node_cubit.dart';
import 'package:go_router/go_router.dart';

/// Node detail: description, children, and the entry point into
/// practice (free session on this node — Phase 7 contract).
class NodeDetailPage extends StatefulWidget {
  const NodeDetailPage({super.key, required this.nodeId, this.cubit});

  final String nodeId;
  final NodeCubit? cubit;

  @override
  State<NodeDetailPage> createState() => _NodeDetailPageState();
}

class _NodeDetailPageState extends State<NodeDetailPage> {
  NodeCubit? _owned;
  bool _started = false;

  @override
  void dispose() {
    _owned?.close();
    super.dispose();
  }

  NodeCubit _resolve(BuildContext context) {
    if (widget.cubit != null) return widget.cubit!;
    _owned ??= NodeCubit(AppScope.of(context).content, widget.nodeId);
    return _owned!;
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return; // load exactly once per page entry
    _started = true;
    _resolve(context).load();
  }

  @override
  Widget build(BuildContext context) {
    final cubit = _resolve(context);
    return BlocBuilder<NodeCubit, NodeState>(
      bloc: cubit,
      builder: (context, state) {
        final node = state.node;
        return Scaffold(
          appBar: AppBar(title: Text(node?.title ?? 'Topic')),
          body: switch (state.status) {
            NodeStatus.initial || NodeStatus.loading =>
              const Center(child: CircularProgressIndicator()),
            NodeStatus.failure => Center(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(state.error ?? 'Could not load this topic.'),
                      const SizedBox(height: 12),
                      FilledButton(
                        onPressed: cubit.load,
                        child: const Text('Retry'),
                      ),
                    ],
                  ),
                ),
              ),
            NodeStatus.ready => ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (node?.description != null) ...[
                    Text(
                      node!.description!,
                      style: Theme.of(context).textTheme.bodyLarge,
                    ),
                    const SizedBox(height: 16),
                  ],
                  FilledButton.icon(
                    onPressed: () =>
                        context.go('/practice/${widget.nodeId}'),
                    icon: const Icon(Icons.play_arrow),
                    label: const Text('Start practice'),
                  ),
                  if (node != null && node.children.isNotEmpty) ...[
                    const SizedBox(height: 24),
                    Text(
                      'Subtopics',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 8),
                    for (final child in node.children)
                      ListTile(
                        leading: const Icon(Icons.subdirectory_arrow_right),
                        title: Text(child.title),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => context.go('/node/${child.id}'),
                      ),
                  ],
                ],
              ),
          },
        );
      },
    );
  }
}
