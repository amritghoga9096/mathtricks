import 'package:material_ui/material_ui.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/shell/app_shell.dart';
import 'package:mathtricks_app/core/events/tenant_change_bus.dart';
import 'package:mathtricks_app/features/rewards/domain/rewards_models.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_cubit.dart';
import 'package:mathtricks_app/features/rewards/presentation/rewards_state.dart';
import 'package:mathtricks_app/shared/widgets/celebration_layer.dart';

/// My Rewards — balances, streak, leaderboard, badges, achievements
/// (Phase 14, D-049).
class RewardsPage extends StatefulWidget {
  const RewardsPage({super.key, this.cubit});

  /// Injected for widget tests (D-046 pattern); null → built from scope.
  final RewardsCubit? cubit;

  @override
  State<RewardsPage> createState() => _RewardsPageState();
}

class _RewardsPageState extends State<RewardsPage> {
  RewardsCubit? _cubit;
  TenantChangeBus? _tenantBus;

  /// Only a cubit this page built itself gets closed here; an injected one
  /// belongs to the caller (and closing it inside a widget test's teardown
  /// hangs, because bloc's close() awaits futures from the pumped zone).
  bool _ownsCubit = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_cubit == null) {
      final injected = widget.cubit;
      _cubit = injected ?? RewardsCubit(AppScope.of(context).rewards);
      _ownsCubit = injected == null;
      // A caller-supplied cubit may already hold data (widget tests); only
      // load when nothing has been fetched yet.
      if (_cubit!.state.phase == RewardsPhase.loading) {
        _cubit!.load();
      }
      // Switching organization changes the leaderboard (Phase 17, D-076).
      _tenantBus = AppScope.maybeOf(context)?.tenantChanges;
      _tenantBus?.addListener(_onTenantChanged);
    }
  }

  void _onTenantChanged() {
    // Quietly re-fetch: the screen is already showing data from the old
    // tenant, and `load()` takes it straight to the loading state.
    _cubit?.load();
  }

  @override
  void dispose() {
    _tenantBus?.removeListener(_onTenantChanged);
    if (_ownsCubit) {
      _cubit?.close();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final cubit = _cubit!;
    return BlocBuilder<RewardsCubit, RewardsState>(
      bloc: cubit,
      builder: (context, state) {
        // Confetti whenever a load lands (D-161): the layer fires on the
        // rising edge of `loaded`, so a manual refresh celebrates too.
        return CelebrationLayer(
          autofire: state.phase == RewardsPhase.loaded,
          child: Scaffold(
            appBar: AppBar(
              leading: const DrawerMenuButton(),
              title: const Text('My rewards'),
              actions: [
                IconButton(
                  tooltip: 'Refresh',
                  onPressed: state.phase == RewardsPhase.loading
                      ? null
                      : cubit.load,
                  icon: const Icon(Icons.refresh),
                ),
              ],
            ),
            body: switch (state.phase) {
              RewardsPhase.loading =>
                const Center(child: CircularProgressIndicator()),
              RewardsPhase.failure => _FailureView(
                  message: state.error ?? 'Something went wrong.',
                  onRetry: cubit.load,
                ),
              RewardsPhase.loaded => _LoadedView(
                  state: state,
                  onRetry: cubit.load,
                ),
            },
          ),
        );
      },
    );
  }
}

class _FailureView extends StatelessWidget {
  const _FailureView({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.cloud_off, size: 40),
            const SizedBox(height: 12),
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 12),
            FilledButton(onPressed: onRetry, child: const Text('Try again')),
          ],
        ),
      ),
    );
  }
}

class _LoadedView extends StatelessWidget {
  const _LoadedView({required this.state, required this.onRetry});

  final RewardsState state;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final snapshot = state.snapshot!;
    final streak = snapshot.streak;
    final theme = Theme.of(context);

    return RefreshIndicator(
      onRefresh: () async => onRetry(),
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // Balances
          Row(
            children: [
              Expanded(
                child: _BalanceCard(
                  icon: Icons.star,
                  label: 'XP',
                  value: '${snapshot.xpBalance}',
                  color: theme.colorScheme.primary,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _BalanceCard(
                  icon: Icons.monetization_on,
                  label: 'Coins',
                  value: '${snapshot.coinBalance}',
                  color: theme.colorScheme.tertiary,
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),

          // Streak
          Card(
            child: ListTile(
              leading: const Text('🔥', style: TextStyle(fontSize: 28)),
              title: Text(
                streak.currentDaily == 0
                    ? 'Start your streak — practice today!'
                    : '${streak.currentDaily}-day streak',
              ),
              subtitle: Text(
                'Best: ${streak.longestDaily} days · '
                'This week: ${streak.currentWeekly} active days',
              ),
            ),
          ),
          const SizedBox(height: 16),

          // Leaderboard (fails soft → empty list)
          Text('Top learners (7 days)', style: theme.textTheme.titleMedium),
          const SizedBox(height: 8),
          if (state.leaderboard.isEmpty)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(16),
                child: Text(
                  'No XP yet this week — be the first on the board!',
                  textAlign: TextAlign.center,
                ),
              ),
            )
          else
            Card(
              child: Column(
                children: [
                  for (final entry in state.leaderboard)
                    ListTile(
                      leading: CircleAvatar(
                        radius: 14,
                        child: Text('${entry.rank}'),
                      ),
                      title: Text(entry.name),
                      trailing: Text(
                        '${entry.xp} XP',
                        style: theme.textTheme.titleSmall,
                      ),
                    ),
                ],
              ),
            ),
          const SizedBox(height: 16),

          // Badges
          Text('Badges', style: theme.textTheme.titleMedium),
          const SizedBox(height: 8),
          if (snapshot.badges.isEmpty)
            const Text('No badges yet — finish practice runs to earn them.')
          else
            Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [
                for (final badge in snapshot.badges)
                  _RewardChip(item: badge),
              ],
            ),
          const SizedBox(height: 16),

          // Achievements
          Text('Achievements', style: theme.textTheme.titleMedium),
          const SizedBox(height: 8),
          if (snapshot.achievements.isEmpty)
            const Text('No achievements yet — keep practicing!')
          else
            Column(
              children: [
                for (final achievement in snapshot.achievements)
                  Card(
                    child: ListTile(
                      leading: _RewardAvatar(item: achievement),
                      title: Text(achievement.name),
                      subtitle: achievement.description.isEmpty
                          ? null
                          : Text(achievement.description),
                      trailing: Text('T${achievement.tier}'),
                    ),
                  ),
              ],
            ),
          const SizedBox(height: 24),
        ],
      ),
    );
  }
}

class _BalanceCard extends StatelessWidget {
  const _BalanceCard({
    required this.icon,
    required this.label,
    required this.value,
    required this.color,
  });

  final IconData icon;
  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            Icon(icon, color: color, size: 32),
            const SizedBox(height: 8),
            Text(value, style: Theme.of(context).textTheme.headlineSmall),
            Text(label, style: Theme.of(context).textTheme.bodySmall),
          ],
        ),
      ),
    );
  }
}

class _RewardChip extends StatelessWidget {
  const _RewardChip({required this.item});

  final RewardItem item;

  @override
  Widget build(BuildContext context) {
    return Chip(
      avatar: _RewardAvatar(item: item),
      label: Text(item.name),
    );
  }
}

class _RewardAvatar extends StatelessWidget {
  const _RewardAvatar({required this.item});

  final RewardItem item;

  @override
  Widget build(BuildContext context) {
    final url = item.iconUrl;
    if (url == null || url.isEmpty) {
      return const CircleAvatar(child: Icon(Icons.emoji_events, size: 18));
    }
    return CircleAvatar(
      child: Image.network(
        url,
        width: 36,
        height: 36,
        fit: BoxFit.cover,
        errorBuilder: (context, error, stackTrace) =>
            const Icon(Icons.emoji_events, size: 18),
      ),
    );
  }
}
