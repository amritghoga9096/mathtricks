import 'package:material_ui/material_ui.dart';
import 'package:mathtricks_app/core/notifications/notification_service.dart';
import 'package:mathtricks_app/core/branding/brand.dart';
import 'package:mathtricks_app/shared/widgets/brand_logo.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// First-run onboarding (D-165): three screens — welcome, how it works,
/// notifications opt-in — then the flag flips and the router lets the
/// user into the sign-in flow. The flag lives in [prefs]; the router
/// reads it synchronously on every redirect.
class OnboardingPage extends StatefulWidget {
  const OnboardingPage({super.key, required this.prefs});

  final SharedPreferences prefs;

  @override
  State<OnboardingPage> createState() => _OnboardingPageState();
}

class _OnboardingPageState extends State<OnboardingPage> {
  final _controller = PageController();
  var _page = 0;
  var _remindersEnabled = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _finish() async {
    await widget.prefs.setBool('onboarded', true);
    if (!mounted) return;
    context.go('/login');
  }

  void _next() {
    if (_page >= 2) {
      _finish();
      return;
    }
    _controller.nextPage(
      duration: const Duration(milliseconds: 300),
      curve: Curves.easeOutCubic,
    );
  }

  Future<void> _enableReminders() async {
    await NotificationService.instance.enableDailyReminder();
    if (!mounted) return;
    setState(() => _remindersEnabled = true);
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(
                onPressed: _finish,
                child: const Text('Skip'),
              ),
            ),
            Expanded(
              child: PageView(
                controller: _controller,
                onPageChanged: (index) => setState(() => _page = index),
                children: [
                  // --- 1: welcome ---
                  _Page(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const BrandLogo(size: 96),
                        const SizedBox(height: 24),
                        Text(
                          'Welcome to ${brandNameOf(context)}',
                          style: text.headlineSmall,
                          textAlign: TextAlign.center,
                        ),
                        const SizedBox(height: 12),
                        Text(
                          'Math practice that works offline and follows '
                          'you everywhere.',
                          style: text.bodyLarge?.copyWith(
                            color: scheme.onSurfaceVariant,
                          ),
                          textAlign: TextAlign.center,
                        ),
                      ],
                    ),
                  ),
                  // --- 2: how it works ---
                  _Page(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text('How it works', style: text.headlineSmall),
                        const SizedBox(height: 24),
                        const _Feature(
                          icon: Icons.cloud_off_outlined,
                          title: 'Practice offline',
                          body: 'Questions are cached — no connection, '
                              'no problem.',
                        ),
                        const _Feature(
                          icon: Icons.sync,
                          title: 'Syncs itself',
                          body: 'Your work uploads the moment you are '
                              'back online.',
                        ),
                        const _Feature(
                          icon: Icons.emoji_events_outlined,
                          title: 'Earn as you learn',
                          body: 'XP, coins, streaks and badges for every '
                              'run.',
                        ),
                      ],
                    ),
                  ),
                  // --- 3: notifications ---
                  _Page(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          Icons.notifications_active_outlined,
                          size: 72,
                          color: scheme.primary,
                        ),
                        const SizedBox(height: 24),
                        Text(
                          'Never miss a streak',
                          style: text.headlineSmall,
                          textAlign: TextAlign.center,
                        ),
                        const SizedBox(height: 12),
                        Text(
                          'One daily reminder keeps the flame alive. You '
                          'can change this any time in Profile.',
                          style: text.bodyLarge?.copyWith(
                            color: scheme.onSurfaceVariant,
                          ),
                          textAlign: TextAlign.center,
                        ),
                        const SizedBox(height: 24),
                        if (_remindersEnabled)
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                Icons.check_circle,
                                color: scheme.primary,
                              ),
                              const SizedBox(width: 8),
                              Text(
                                'Reminders on',
                                style: text.titleMedium?.copyWith(
                                  color: scheme.primary,
                                ),
                              ),
                            ],
                          )
                        else
                          OutlinedButton.icon(
                            onPressed: _enableReminders,
                            icon: const Icon(Icons.notifications_none),
                            label: const Text('Enable reminders'),
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            // --- dots + action ---
            Padding(
              padding: const EdgeInsets.all(24),
              child: Row(
                children: [
                  for (var i = 0; i < 3; i++)
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 200),
                      margin: const EdgeInsets.only(right: 6),
                      width: i == _page ? 20 : 8,
                      height: 8,
                      decoration: BoxDecoration(
                        color: i == _page
                            ? scheme.primary
                            : scheme.outlineVariant,
                        borderRadius: BorderRadius.circular(999),
                      ),
                    ),
                  const Spacer(),
                  FilledButton(
                    onPressed: _next,
                    child: Text(_page >= 2 ? 'Get started' : 'Next'),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Page extends StatelessWidget {
  const _Page({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 32),
      child: Center(
        child: SingleChildScrollView(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: child,
          ),
        ),
      ),
    );
  }
}

class _Feature extends StatelessWidget {
  const _Feature({
    required this.icon,
    required this.title,
    required this.body,
  });

  final IconData icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: scheme.primaryContainer,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Icon(icon, color: scheme.onPrimaryContainer),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: text.titleMedium),
                const SizedBox(height: 2),
                Text(
                  body,
                  style: text.bodySmall?.copyWith(
                    color: scheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
