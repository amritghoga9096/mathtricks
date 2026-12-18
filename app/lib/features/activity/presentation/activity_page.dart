import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/theme/app_tokens.dart';
import 'package:mathtricks_app/core/database/app_database.dart';
import 'package:mathtricks_app/features/activity/presentation/activity_cubit.dart';
import 'package:mathtricks_app/features/activity/presentation/activity_state.dart';

/// My Activity (D-164): totals up top, recent local sessions below.
///
/// [cubit] is injectable for widget tests (D-046 pattern); production
/// builds it from the scope's database on first dependency change.
class ActivityPage extends StatefulWidget {
  const ActivityPage({super.key, this.cubit});

  final ActivityCubit? cubit;

  @override
  State<ActivityPage> createState() => _ActivityPageState();
}

class _ActivityPageState extends State<ActivityPage> {
  ActivityCubit? _cubit;
  var _ownsCubit = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_cubit != null) return;
    final injected = widget.cubit;
    if (injected != null) {
      _cubit = injected;
    } else {
      final db = AppScope.maybeOf(context)?.db;
      if (db == null) return; // bare harness — empty state below
      _cubit = ActivityCubit(db);
      _ownsCubit = true;
    }
    _cubit!.load();
  }

  @override
  void dispose() {
    if (_ownsCubit) _cubit?.close();
    super.dispose();
  }

  String _date(DateTime time) {
    final local = time.toLocal();
    final month = local.month.toString().padLeft(2, '0');
    final day = local.day.toString().padLeft(2, '0');
    return '${local.year}-$month-$day';
  }

  @override
  Widget build(BuildContext context) {
    final tokens = Theme.of(context).extension<AppTokens>() ?? AppTokens.light;
    final text = Theme.of(context).textTheme;
    final cubit = _cubit;

    return Scaffold(
      appBar: AppBar(title: const Text('My activity')),
      body: cubit == null
          ? const _EmptyView()
          : BlocBuilder<ActivityCubit, ActivityState>(
              bloc: cubit,
              builder: (context, state) {
                return switch (state.phase) {
                  ActivityPhase.loading =>
                    const Center(child: CircularProgressIndicator()),
                  ActivityPhase.failure => Center(
                      child: Padding(
                        padding: EdgeInsets.all(tokens.spacingLg),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              state.error ?? 'Something went wrong.',
                              textAlign: TextAlign.center,
                            ),
                            SizedBox(height: tokens.spacingMd),
                            FilledButton(
                              onPressed: cubit.load,
                              child: const Text('Try again'),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ActivityPhase.loaded => state.sessions.isEmpty
                      ? const _EmptyView()
                      : ListView(
                          padding: EdgeInsets.all(tokens.spacingMd),
                          children: [
                            Row(
                              children: [
                                Expanded(
                                  child: _StatCard(
                                    label: 'Sessions',
                                    value: '${state.totalSessions}',
                                  ),
                                ),
                                SizedBox(width: tokens.spacingSm),
                                Expanded(
                                  child: _StatCard(
                                    label: 'Questions',
                                    value: '${state.totalAnswered}',
                                  ),
                                ),
                                SizedBox(width: tokens.spacingSm),
                                Expanded(
                                  child: _StatCard(
                                    label: 'Accuracy',
                                    value: state.accuracyPercent < 0
                                        ? '—'
                                        : '${state.accuracyPercent}%',
                                  ),
                                ),
                              ],
                            ),
                            SizedBox(height: tokens.spacingMd),
                            Text('Recent sessions', style: text.titleMedium),
                            SizedBox(height: tokens.spacingSm),
                            for (final session in state.sessions)
                              Padding(
                                padding:
                                    EdgeInsets.only(bottom: tokens.spacingSm),
                                child: _SessionTile(
                                  session: session,
                                  date: _date(session.createdAt),
                                ),
                              ),
                          ],
                        ),
                };
              },
            ),
    );
  }
}

class _StatCard extends StatelessWidget {
  const _StatCard({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: scheme.outlineVariant.withValues(alpha: 0.6)),
      ),
      child: Column(
        children: [
          Text(value, style: text.titleLarge?.copyWith(color: scheme.primary)),
          const SizedBox(height: 2),
          Text(
            label,
            style: text.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
          ),
        ],
      ),
    );
  }
}

class _SessionTile extends StatelessWidget {
  const _SessionTile({required this.session, required this.date});

  final LocalSession session;
  final String date;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final done = session.status != 'open';
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: scheme.outlineVariant.withValues(alpha: 0.6)),
      ),
      child: Row(
        children: [
          Icon(
            done ? Icons.check_circle_outline : Icons.radio_button_unchecked,
            size: 20,
            color: done ? scheme.primary : scheme.outline,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  session.nodeId,
                  style: text.bodyMedium,
                  overflow: TextOverflow.ellipsis,
                ),
                Text(
                  date,
                  style: text.bodySmall?.copyWith(
                    color: scheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Text(
            '${session.correctCount}/${session.totalQuestions}',
            style: text.titleSmall?.copyWith(
              color: session.correctCount == session.totalQuestions &&
                      session.totalQuestions > 0
                  ? scheme.primary
                  : scheme.onSurface,
            ),
          ),
        ],
      ),
    );
  }
}

class _EmptyView extends StatelessWidget {
  const _EmptyView();

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.insights_outlined,
              size: 48,
              color: Theme.of(context).colorScheme.outline,
            ),
            const SizedBox(height: 12),
            Text('No activity yet', style: text.titleMedium),
            const SizedBox(height: 4),
            Text(
              'Finish a practice run and it will show up here.',
              textAlign: TextAlign.center,
              style: text.bodySmall?.copyWith(
                color: Theme.of(context).colorScheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
