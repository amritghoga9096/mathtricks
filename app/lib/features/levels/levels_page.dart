import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/core/ads/ad_service.dart';

/// Levels list (D-169): the learner's path through published levels —
/// locked cards offer a rewarded-ad unlock, open cards start a session.
class LevelsPage extends StatefulWidget {
  const LevelsPage({super.key});

  @override
  State<LevelsPage> createState() => _LevelsPageState();
}

class _LevelsPageState extends State<LevelsPage> {
  List<Map<String, dynamic>> _levels = [];
  bool _loading = true;
  String? _error;
  String? _unlockingId; // level currently waiting on a rewarded ad

  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // AppScope lookup needs didChangeDependencies (dependOn is illegal
    // inside initState) — first call only, like PlusSection.
    if (_started) return;
    _started = true;
    // Deferred past the build phase: _load's first act is setState, and
    // setState during didChangeDependencies throws ("called during
    // build"), which killed the load and left the spinner spinning.
    Future.microtask(_load);
  }

  Future<void> _load() async {
    final scope = AppScope.maybeOf(context);
    if (scope == null) {
      setState(() {
        _loading = false;
        _error = 'Not signed in.';
      });
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final resp = await scope.api.dio.get<dynamic>(
        '/api/v1/progress/levels',
      );
      final data = resp.data;
      final rows = <Map<String, dynamic>>[];
      if (data is List) {
        for (final row in data) {
          if (row is Map<String, dynamic>) rows.add(row);
        }
      }
      rows.sort((a, b) {
        final ao = (a['display_order'] as num?)?.toInt() ?? 0;
        final bo = (b['display_order'] as num?)?.toInt() ?? 0;
        return ao.compareTo(bo);
      });
      if (mounted) {
        setState(() {
          _levels = rows;
          _loading = false;
        });
      }
    } catch (err) {
      debugPrint('levels load failed: $err');
      if (mounted) {
        setState(() {
          _loading = false;
          _error = 'Could not load levels. Check your connection.';
        });
      }
    }
  }

  Future<void> _adUnlock(Map<String, dynamic> level) async {
    final id = level['id'] as String?;
    if (id == null || _unlockingId != null) return;
    setState(() => _unlockingId = id);
    try {
      final earned = await AdService.instance.showRewarded();
      if (!mounted) return;
      if (!earned) {
        await _message(
          'Rewarded ads are not available here',
          'Watch the short ad on your phone to unlock this level — '
              'it only takes a few seconds.',
        );
        return;
      }
      final scope = AppScope.maybeOf(context);
      await scope?.api.dio.post<dynamic>(
        '/api/v1/progress/levels/$id/ad-unlock',
      );
      await _load();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unlocked ${level['name'] ?? 'level'}!')),
        );
      }
    } catch (err) {
      debugPrint('ad unlock failed: $err');
      if (mounted) {
        await _message(
          'Unlock failed',
          'Could not record the unlock — check your connection and try again.',
        );
      }
    } finally {
      if (mounted) setState(() => _unlockingId = null);
    }
  }

  Future<void> _message(String title, String body) {
    return showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(title),
        content: Text(body),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: const Text('OK'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Levels')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(
                    children: [
                      const SizedBox(height: 96),
                      Icon(
                        Icons.cloud_off,
                        size: 56,
                        color: scheme.outline,
                      ),
                      const SizedBox(height: 16),
                      Center(
                        child: Text(
                          _error!,
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.bodyLarge,
                        ),
                      ),
                      const SizedBox(height: 16),
                      Center(
                        child: FilledButton.tonal(
                          onPressed: _load,
                          child: const Text('Try again'),
                        ),
                      ),
                    ],
                  )
                : _levels.isEmpty
                    ? ListView(
                        children: [
                          const SizedBox(height: 96),
                          Icon(
                            Icons.stairs,
                            size: 56,
                            color: scheme.outline,
                          ),
                          const SizedBox(height: 16),
                          Center(
                            child: Text(
                              'No levels published yet',
                              style: Theme.of(context).textTheme.titleLarge,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Center(
                            child: Text(
                              'Levels appear here the moment they are '
                              'published — check back soon.',
                              textAlign: TextAlign.center,
                              style: Theme.of(context)
                                  .textTheme
                                  .bodyMedium
                                  ?.copyWith(
                                    color: scheme.onSurfaceVariant,
                                  ),
                            ),
                          ),
                        ],
                      )
                    : ListView.separated(
                        padding: const EdgeInsets.all(16),
                        itemCount: _levels.length,
                        separatorBuilder: (_, __) =>
                            const SizedBox(height: 12),
                        itemBuilder: (context, index) => _LevelCard(
                          level: _levels[index],
                          unlocking:
                              _unlockingId == _levels[index]['id'],
                          onAdUnlock: () => _adUnlock(_levels[index]),
                          onStart: () => context.go(
                            '/levels/${_levels[index]['id']}/play',
                          ),
                        ),
                      ),
      ),
    );
  }
}

class _LevelCard extends StatelessWidget {
  const _LevelCard({
    required this.level,
    required this.unlocking,
    required this.onAdUnlock,
    required this.onStart,
  });

  final Map<String, dynamic> level;
  final bool unlocking;
  final VoidCallback onAdUnlock;
  final VoidCallback onStart;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final unlocked = level['unlocked'] == true;
    final completed = level['completed'] == true;
    final locked = !unlocked;
    final name = (level['name'] as String?) ?? 'Level';
    final description = level['description'] as String?;
    final questionCount = (level['question_count'] as num?)?.toInt() ?? 0;
    final xp = (level['xp_reward'] as num?)?.toInt() ?? 0;
    final coins = (level['coin_reward'] as num?)?.toInt() ?? 0;
    final attempts = (level['attempts_count'] as num?)?.toInt() ?? 0;
    final bestScore = (level['best_score'] as num?)?.toInt() ?? 0;
    final bestPct = (level['best_accuracy_pct'] as num?)?.toInt() ?? 0;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: completed
              ? scheme.primary.withValues(alpha: 0.45)
              : scheme.outlineVariant.withValues(alpha: 0.6),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              CircleAvatar(
                backgroundColor: locked
                    ? scheme.surfaceContainerHighest
                    : completed
                        ? scheme.primaryContainer
                        : scheme.tertiaryContainer,
                child: Icon(
                  locked
                      ? Icons.lock_outline
                      : completed
                          ? Icons.check_circle_outline
                          : Icons.stairs,
                  size: 20,
                  color: locked
                      ? scheme.onSurfaceVariant
                      : completed
                          ? scheme.primary
                          : scheme.onTertiaryContainer,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(name, style: text.titleMedium),
              ),
              if (completed)
                Chip(
                  label: const Text('Done'),
                  visualDensity: VisualDensity.compact,
                  backgroundColor: scheme.primaryContainer,
                  side: BorderSide.none,
                ),
            ],
          ),
          if (description != null && description.isNotEmpty) ...[
            const SizedBox(height: 8),
            Text(
              description,
              style: text.bodyMedium?.copyWith(
                color: scheme.onSurfaceVariant,
              ),
            ),
          ],
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              _metaChip(context, Icons.help_outline, '$questionCount questions'),
              if (xp > 0) _metaChip(context, Icons.bolt, '+$xp XP'),
              if (coins > 0) _metaChip(context, Icons.circle, '+$coins'),
              if (attempts > 0)
                _metaChip(
                  context,
                  Icons.emoji_events_outlined,
                  'Best $bestScore ($bestPct%)',
                ),
            ],
          ),
          const SizedBox(height: 14),
          Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              if (locked)
                FilledButton.tonalIcon(
                  onPressed: unlocking ? null : onAdUnlock,
                  icon: unlocking
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.ondemand_video, size: 18),
                  label: Text(unlocking ? 'Opening…' : 'Watch ad to unlock'),
                )
              else
                FilledButton(
                  onPressed: onStart,
                  child: Text(completed ? 'Replay' : 'Start'),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _metaChip(BuildContext context, IconData icon, String label) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 13, color: scheme.onSurfaceVariant),
          const SizedBox(width: 4),
          Text(
            label,
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                  color: scheme.onSurfaceVariant,
                ),
          ),
        ],
      ),
    );
  }
}
