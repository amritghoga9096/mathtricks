import 'package:flutter_animate/flutter_animate.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/theme/app_tokens.dart';
import 'package:mathtricks_app/app/shell/app_shell.dart';
import 'package:mathtricks_app/app/theme/theme_mode_button.dart';
import 'package:mathtricks_app/features/auth/presentation/organization_switcher.dart';
import 'package:mathtricks_app/shared/widgets/action_card.dart';
import 'package:mathtricks_app/shared/widgets/brand_mark.dart';
import 'package:go_router/go_router.dart';

/// Home shell — browse entry + sync status surface (§9, D-047).
///
/// Restyled in D-161 as a greeting header over action cards with
/// one-shot entrance animations; navigation targets, labels and the
/// test-visible strings ('MathTricks', 'Offline-first math practice')
/// are unchanged.
class HomePage extends StatelessWidget {
  const HomePage({super.key});

  static String _greeting() {
    final hour = DateTime.now().hour;
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  }

  @override
  Widget build(BuildContext context) {
    final tokens =
        Theme.of(context).extension<AppTokens>() ?? AppTokens.light;
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        leading: const DrawerMenuButton(),
        title: const Text('MathTricks'),
        // Theme cycle (D-161) + tenant switcher (D-076): the switcher
        // renders only when the account belongs to an organization, so a
        // solo learner sees the old bar unchanged.
        actions: const [ThemeModeButton(), OrganizationSwitcherAction()],
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(tokens.spacingMd),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  children: [
                    const BrandMark(size: 52),
                    SizedBox(width: tokens.spacingMd),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(_greeting(), style: text.titleLarge),
                          const SizedBox(height: 2),
                          Text(
                            'Offline-first math practice',
                            style: text.bodyMedium?.copyWith(
                              color: scheme.onSurfaceVariant,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                )
                    .animate()
                    .fadeIn(duration: 300.ms)
                    .slideY(
                      begin: -0.05,
                      end: 0,
                      duration: 350.ms,
                      curve: Curves.easeOutCubic,
                    ),
                SizedBox(height: tokens.spacingMd),
                ActionCard(
                  icon: Icons.explore_outlined,
                  title: 'Browse content',
                  subtitle:
                      'Pick a topic and practice — works even without '
                      'a connection once downloaded.',
                  onTap: () => context.go('/categories'),
                )
                    .animate()
                    .fadeIn(delay: 80.ms, duration: 300.ms)
                    .slideY(
                      begin: 0.05,
                      end: 0,
                      duration: 350.ms,
                      curve: Curves.easeOutCubic,
                    ),
                SizedBox(height: tokens.spacingSm),
                ActionCard(
                  icon: Icons.emoji_events_outlined,
                  title: 'My rewards',
                  subtitle: 'XP, coins, streaks and badges — your '
                      'progress at a glance.',
                  onTap: () => context.go('/rewards'),
                )
                    .animate()
                    .fadeIn(delay: 140.ms, duration: 300.ms)
                    .slideY(
                      begin: 0.05,
                      end: 0,
                      duration: 350.ms,
                      curve: Curves.easeOutCubic,
                    ),
                SizedBox(height: tokens.spacingSm),
                Align(
                  alignment: Alignment.center,
                  child: TextButton(
                    onPressed: () => context.go('/login'),
                    child: const Text('Account'),
                  ),
                ),
                SizedBox(height: tokens.spacingLg),
                const _SyncStatusLine(),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Pending count + last-synced + manual "Sync now" (§9 surface).
/// Hidden when no AppScope engine is present (minimal test harnesses).
class _SyncStatusLine extends StatelessWidget {
  const _SyncStatusLine();

  String _ago(DateTime time) {
    final delta = DateTime.now().toUtc().difference(time.toUtc());
    if (delta.inMinutes < 1) return 'just now';
    if (delta.inMinutes < 60) return '${delta.inMinutes}m ago';
    if (delta.inHours < 24) return '${delta.inHours}h ago';
    return '${delta.inDays}d ago';
  }

  @override
  Widget build(BuildContext context) {
    final engine = AppScope.maybeOf(context)?.engine;
    if (engine == null) return const SizedBox.shrink();
    return ListenableBuilder(
      listenable: engine,
      builder: (context, _) {
        final pending = engine.pendingCount;
        final blocked = engine.blockedCount;
        final syncing = engine.syncing;
        final online = engine.isOnline;
        final last = engine.lastSyncAt;

        final String label;
        if (syncing) {
          label = 'Syncing…';
        } else if (pending > 0) {
          label = '$pending event${pending == 1 ? '' : 's'} pending';
        } else if (blocked > 0) {
          // Refused by a school that no longer includes this account (D-111).
          // Saying "pending" forever would be a lie; saying nothing would lose
          // the work quietly, which is what D-110 was about.
          label = '$blocked event${blocked == 1 ? '' : 's'} could not be sent';
        } else if (online == false) {
          label = 'Offline — will sync when back online';
        } else if (last != null) {
          label = 'Synced ${_ago(last)}';
        } else {
          label = 'Up to date';
        }

        final IconData icon;
        if (syncing) {
          icon = Icons.sync;
        } else if (online == false || pending > 0) {
          icon = Icons.cloud_off;
        } else {
          icon = Icons.cloud_done;
        }

        return Row(
          mainAxisAlignment: MainAxisAlignment.center,
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 16),
            const SizedBox(width: 6),
            Flexible(child: Text(label, style: Theme.of(context).textTheme.bodySmall)),
            TextButton(
              onPressed: syncing ? null : engine.syncNow,
              child: const Text('Sync now'),
            ),
          ],
        );
      },
    );
  }
}
