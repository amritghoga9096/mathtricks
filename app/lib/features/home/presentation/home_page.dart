import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/theme/app_tokens.dart';
import 'package:mathtricks_app/features/auth/presentation/organization_switcher.dart';
import 'package:go_router/go_router.dart';

/// Home shell — browse entry + sync status surface (§9, D-047).
class HomePage extends StatelessWidget {
  const HomePage({super.key});

  @override
  Widget build(BuildContext context) {
    final tokens =
        Theme.of(context).extension<AppTokens>() ?? AppTokens.light;
    return Scaffold(
      appBar: AppBar(
        title: const Text('MathTricks'),
        // Tenant switcher (D-076): rendered only when the account belongs to
        // an organization, so a solo learner sees the old bar unchanged.
        actions: const [OrganizationSwitcherAction()],
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(tokens.spacingMd),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  'Offline-first math practice',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                SizedBox(height: tokens.spacingSm),
                const Text(
                  'Pick a topic and practice — works even without '
                  'a connection once downloaded.',
                  textAlign: TextAlign.center,
                ),
                SizedBox(height: tokens.spacingLg),
                FilledButton.icon(
                  onPressed: () => context.go('/categories'),
                  icon: const Icon(Icons.explore_outlined),
                  label: const Text('Browse content'),
                ),
                const SizedBox(height: 12),
                FilledButton.tonalIcon(
                  onPressed: () => context.go('/rewards'),
                  icon: const Icon(Icons.emoji_events_outlined),
                  label: const Text('My rewards'),
                ),
                const SizedBox(height: 8),
                TextButton(
                  onPressed: () => context.go('/login'),
                  child: const Text('Account'),
                ),
                const SizedBox(height: 24),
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
