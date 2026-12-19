import 'dart:async';

import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';

import 'package:google_mobile_ads/google_mobile_ads.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/core/ads/ad_service.dart';
import 'package:mathtricks_app/core/branding/brand.dart';
import 'package:mathtricks_app/core/notifications/push_service.dart';
import 'package:mathtricks_app/core/payments/checkout_service.dart';
import 'package:mathtricks_app/app/theme/app_tokens.dart';
import 'package:mathtricks_app/app/shell/app_shell.dart';
import 'package:mathtricks_app/app/theme/theme_mode_button.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'package:mathtricks_app/features/auth/presentation/organization_switcher.dart';
import 'package:mathtricks_app/features/categories/domain/content_models.dart';
import 'package:mathtricks_app/shared/widgets/action_card.dart';
import 'package:mathtricks_app/shared/widgets/brand_logo.dart';
import 'package:go_router/go_router.dart';

/// Home shell — browse entry + sync status surface (§9, D-047).
///
/// Restyled in D-161 as a greeting header over action cards with
/// one-shot entrance animations; navigation targets, labels and the
/// test-visible strings (brand default, 'Offline-first math practice')
/// are unchanged. D-167 adds the "How a day goes" story strip, a
/// wide-screen two-column layout (>= 900 px) and an account button.
///
/// D-174 turns the first card slot into the aspirant quiz hub: one
/// gradient card per published subject root with its question count.
/// When the tree is empty, unreachable, or the host has no AppScope
/// (widget tests), the original Browse card renders instead — so the
/// pinned strings and every existing test keep passing.
/// that points signed-in learners at their profile instead of /login.
class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  /// Re-entry guard: didChangeDependencies can fire again (theme/media
  /// changes) — the tree is fetched once, same pattern as D-169.
  bool _started = false;

  /// Published subject roots (D-174). Empty = browse-card fallback.
  List<ContentNodeModel> _roots = const [];

  static String _greeting() {
    final hour = DateTime.now().hour;
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  }

  /// Guest → 'Account' (the D-151 login entry); signed in → 'My profile'.
  /// Built without a BlocBuilder when no AppScope exists (test harnesses).
  static Widget _accountButton(BuildContext context) {
    final auth = AppScope.maybeOf(context)?.auth;
    if (auth == null) {
      return TextButton(
        onPressed: () => context.go('/login'),
        child: const Text('Account'),
      );
    }
    return BlocBuilder<AuthCubit, AuthState>(
      bloc: auth,
      builder: (context, state) {
        final signedIn = state.user != null;
        return TextButton(
          onPressed: () => context.go(signedIn ? '/profile' : '/login'),
          child: Text(signedIn ? 'My profile' : 'Account'),
        );
      },
    );
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    // Deferred past the build phase — setState during didChangeDependencies
    // throws ("called during build"), the D-169 lesson.
    Future.microtask(_load);
  }

  Future<void> _load() async {
    final scope = AppScope.maybeOf(context);
    if (scope == null) {
      return; // test hosts without a scope keep the browse card
    }
    try {
      final tree = await scope.content.fetchTree();
      if (!mounted) return;
      setState(() => _roots = tree);
    } catch (_) {
      // Offline or endpoint down: hub stays hidden, browse card shows.
    }
  }

  @override
  Widget build(BuildContext context) {
    final tokens =
        Theme.of(context).extension<AppTokens>() ?? AppTokens.light;
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;

    final header = Row(
      children: [
        const BrandLogo(size: 52),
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
        );

    final browse = ActionCard(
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
        );

    final levels = ActionCard(
      icon: Icons.stairs,
      title: 'Level challenges',
      subtitle: 'Timed levels with XP and coins — clear one to open '
          'the next.',
      onTap: () => context.go('/levels'),
    )
        .animate()
        .fadeIn(delay: 110.ms, duration: 300.ms)
        .slideY(
          begin: 0.05,
          end: 0,
          duration: 350.ms,
          curve: Curves.easeOutCubic,
        );

    final rewards = ActionCard(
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
        );

    final story = const _HowDayGoes()
        .animate()
        .fadeIn(delay: 200.ms, duration: 300.ms)
        .slideY(
          begin: 0.05,
          end: 0,
          duration: 350.ms,
          curve: Curves.easeOutCubic,
        );

    final left = [
      header,
      SizedBox(height: tokens.spacingMd),
      if (_roots.isNotEmpty)
        _QuizHubSection(roots: _roots)
      else
        browse,
      SizedBox(height: tokens.spacingSm),
      levels,
      SizedBox(height: tokens.spacingSm),
      rewards,
    ];
    final right = [
      story,
      SizedBox(height: tokens.spacingSm),
      Center(child: _accountButton(context)),
      SizedBox(height: tokens.spacingLg),
      const _SyncStatusLine(),
      SizedBox(height: tokens.spacingMd),
      const _HomeBanner(),
    ];

    return Scaffold(
      appBar: AppBar(
        leading: const DrawerMenuButton(),
        title: Text(brandNameOf(context)),
        // Theme cycle (D-161) + tenant switcher (D-076): the switcher
        // renders only when the account belongs to an organization, so a
        // solo learner sees the old bar unchanged.
        actions: const [ThemeModeButton(), OrganizationSwitcherAction()],
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(tokens.spacingMd),
          child: LayoutBuilder(
            builder: (context, constraints) {
              // Below 900 px (and in every widget test, which runs at 800)
              // the layout is the original single column, unchanged.
              if (constraints.maxWidth < 900) {
                return ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 420),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      ...left,
                      ...right,
                    ],
                  ),
                );
              }
              return ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 820),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: left,
                      ),
                    ),
                    SizedBox(width: tokens.spacingMd),
                    SizedBox(
                      width: 320,
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: right,
                      ),
                    ),
                  ],
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}

/// Story strip: the product day in three beats (D-167 — the landing page
/// narrative, restated where a learner actually lands). Static copy, so it
/// renders identically in tests and offline.
/// D-174 — the aspirant quiz hub: one gradient card per subject root.
///
/// Cards navigate straight into the existing node drill-down, and the
/// entrance stagger is one-shot (D-161 rule) so `pumpAndSettle` settles.
class _QuizHubSection extends StatelessWidget {
  const _QuizHubSection({required this.roots});

  final List<ContentNodeModel> roots;

  static const _palettes = <List<Color>>[
    [Color(0xFF4F46E5), Color(0xFF7C3AED)], // indigo → violet
    [Color(0xFF0D9488), Color(0xFF059669)], // teal → emerald
    [Color(0xFFBE123C), Color(0xFFDB2777)], // rose → pink
    [Color(0xFFC2410C), Color(0xFFD97706)], // orange → amber
    [Color(0xFF0369A1), Color(0xFF2563EB)], // ocean → blue
    [Color(0xFF6D28D9), Color(0xFFC026D3)], // violet → fuchsia
  ];

  List<Color> _paletteFor(ContentNodeModel node) {
    final seed = node.title.isEmpty ? node.id : node.title;
    return _palettes[seed.hashCode.abs() % _palettes.length];
  }

  static String _caption(ContentNodeModel node) {
    final count = node.questionCount;
    if (count > 0) {
      return '$count question${count == 1 ? '' : 's'}';
    }
    return node.description ?? '';
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;

    final sectionHeader = Row(
      children: [
        Expanded(
          child: Text('Quiz hub', style: text.titleMedium),
        ),
        TextButton(
          onPressed: () => context.go('/categories'),
          child: const Text('See all'),
        ),
      ],
    );

    final grid = GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 10,
      crossAxisSpacing: 10,
      childAspectRatio: 1.45,
      children: [
        for (final entry in roots.asMap().entries)
          _subjectCard(context, text, entry.value, entry.key),
      ],
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        sectionHeader,
        grid,
      ],
    )
        .animate()
        .fadeIn(duration: 300.ms)
        .slideY(
          begin: 0.05,
          end: 0,
          duration: 350.ms,
          curve: Curves.easeOutCubic,
        );
  }

  Widget _subjectCard(
    BuildContext context,
    TextTheme? text,
    ContentNodeModel node,
    int index,
  ) {
    final colors = _paletteFor(node);
    final caption = _caption(node);
    final monogram = (node.title.isEmpty ? '?' : node.title[0]).toUpperCase();

    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(18),
        onTap: () => context.go('/node/${node.id}'),
        child: Ink(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: colors,
            ),
            borderRadius: BorderRadius.circular(18),
            boxShadow: [
              BoxShadow(
                color: colors.first.withValues(alpha: 0.35),
                blurRadius: 10,
                offset: const Offset(0, 4),
              ),
            ],
          ),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      width: 30,
                      height: 30,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.22),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Text(
                        monogram,
                        style: text?.labelLarge?.copyWith(
                          color: Colors.white,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    const Spacer(),
                    const Icon(
                      Icons.arrow_outward,
                      size: 16,
                      color: Colors.white70,
                    ),
                  ],
                ),
                const Spacer(),
                Text(
                  node.title,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: text?.titleSmall?.copyWith(
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                if (caption.isNotEmpty)
                  Text(
                    caption,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: text?.labelSmall?.copyWith(
                      color: Colors.white70,
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    )
        .animate()
        .fadeIn(
          delay: Duration(milliseconds: 40 + index * 50),
          duration: 260.ms,
        )
        .slideY(
          begin: 0.06,
          end: 0,
          duration: 320.ms,
          curve: Curves.easeOutCubic,
        );
  }
}

class _HowDayGoes extends StatelessWidget {
  const _HowDayGoes();

  @override
  Widget build(BuildContext context) {
    final tokens =
        Theme.of(context).extension<AppTokens>() ?? AppTokens.light;
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    return Container(
      padding: EdgeInsets.all(tokens.spacingMd),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: scheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('How a day goes', style: text.titleSmall),
          SizedBox(height: tokens.spacingSm),
          _beat(
            context,
            Icons.explore_outlined,
            'One topic at a time',
            'Short sets that fit a five-minute break.',
          ),
          SizedBox(height: tokens.spacingSm),
          _beat(
            context,
            Icons.cloud_off_outlined,
            'No signal? No problem',
            'Practice offline — progress syncs when you are back.',
          ),
          SizedBox(height: tokens.spacingSm),
          _beat(
            context,
            Icons.local_fire_department_outlined,
            'Streaks that survive real life',
            'Five minutes is enough to keep it alive.',
          ),
        ],
      ),
    );
  }

  Widget _beat(
    BuildContext context,
    IconData icon,
    String title,
    String subtitle,
  ) {
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 18, color: scheme.primary),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: text.bodyMedium?.copyWith(
                fontWeight: FontWeight.w600,
              )),
              Text(
                subtitle,
                style: text.bodySmall?.copyWith(
                  color: scheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

/// AdMob banner slot (D-170). Renders nothing on web, desktop, or in
/// widget tests — AdService.supported is false there, so the plugin is
/// never touched on those platforms.
class _HomeBanner extends StatefulWidget {
  const _HomeBanner();

  @override
  State<_HomeBanner> createState() => _HomeBannerState();
}

class _HomeBannerState extends State<_HomeBanner> {
  BannerAd? _ad;
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // AppScope lookup is a dependOn — illegal inside initState, which
    // would assert in debug the moment a real scope is above us.
    if (_started) return;
    _started = true;
    Future.microtask(_load);
  }

  Future<void> _load() async {
    // Push registration (D-172): fires whenever Home mounts for a
    // signed-in learner; PushService dedupes the token, so repeat mounts
    // are free and the rate limit holds.
    final scope = AppScope.maybeOf(context);
    if (scope != null && scope.auth.state.user != null) {
      unawaited(PushService.instance.register(scope.api));
      // Plus = ad-free (privacy policy promise, D-171b). Failures keep
      // the cache empty, so a free learner still gets the banner.
      final premium = await CheckoutService.fetchPremium(scope.api);
      if (premium || !mounted) return;
    }
    final ad = await AdService.instance.loadBanner();
    if (ad != null && mounted) setState(() => _ad = ad);
  }

  @override
  Widget build(BuildContext context) {
    final ad = _ad;
    if (!AdService.instance.supported || ad == null) {
      return const SizedBox.shrink();
    }
    return Center(
      child: SizedBox(
        width: ad.size.width.toDouble(),
        height: ad.size.height.toDouble(),
        child: AdWidget(ad: ad),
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
