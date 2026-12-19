import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/core/notifications/notification_service.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'package:mathtricks_app/shared/widgets/confirm_dialog.dart';
import 'package:mathtricks_app/shared/widgets/brand_mark.dart';
import 'package:mathtricks_app/features/profile/presentation/plus_section.dart';

/// Profile (D-164): identity, appearance, notifications, account, sign
/// out — the proper user area the app never had.
///
/// [auth] is injectable for widget tests; production reads AppScope.
/// Sections degrade gracefully in bare harnesses (no scope → identity
/// only), so a missing dependency renders, it never throws.
class ProfilePage extends StatefulWidget {
  const ProfilePage({super.key, this.auth});

  final AuthCubit? auth;

  @override
  State<ProfilePage> createState() => _ProfilePageState();
}

class _ProfilePageState extends State<ProfilePage> {
  SharedPreferences? _prefs;
  var _reminderOn = false;

  @override
  void initState() {
    super.initState();
    _loadPrefs();
  }

  Future<void> _loadPrefs() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      if (!mounted) return;
      setState(() {
        _prefs = prefs;
        _reminderOn = prefs.getBool('daily_reminder') ?? false;
      });
    } catch (_) {
      // No store (bare test harness) — the toggle simply stays off.
    }
  }

  Future<void> _setReminder(bool value) async {
    setState(() => _reminderOn = value);
    if (value) {
      await NotificationService.instance.enableDailyReminder();
    } else {
      await NotificationService.instance.disableDailyReminder();
    }
    await _prefs?.setBool('daily_reminder', value);
  }

  @override
  Widget build(BuildContext context) {
    final scope = AppScope.maybeOf(context);
    final cubit = widget.auth ?? scope?.auth;
    if (cubit == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Profile')),
        body: const Center(child: Text('Profile')),
      );
    }

    final theme = scope?.theme;
    return Scaffold(
      appBar: AppBar(title: const Text('Profile')),
      body: BlocBuilder<AuthCubit, AuthState>(
        bloc: cubit,
        builder: (context, state) {
          final user = state.user;
          final org = state.activeOrganization;
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              // --- identity ---
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Theme.of(context).colorScheme.surfaceContainerLow,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(
                    color: Theme.of(context)
                        .colorScheme
                        .outlineVariant
                        .withValues(alpha: 0.6),
                  ),
                ),
                child: Row(
                  children: [
                    const BrandMark(size: 56),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            user?.displayName ?? 'Guest',
                            style: Theme.of(context).textTheme.titleLarge,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 2),
                          Text(
                            user?.email ?? 'Not signed in',
                            style: Theme.of(context).textTheme.bodyMedium,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 6,
                            runSpacing: 6,
                            children: [
                              _Chip(
                                label: user?.emailVerified == true
                                    ? 'Email verified'
                                    : 'Email unverified',
                                positive: user?.emailVerified == true,
                              ),
                              if (user?.mfaEnabled == true)
                                const _Chip(label: 'MFA on', positive: true),
                              _Chip(
                                label: org?.name ?? 'Platform content',
                                positive: org != null,
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),

              // --- plus plan (D-171b): upgrade sheet / active expiry ---
              if (user != null) ...[
                PlusSection(email: user.email),
                const SizedBox(height: 16),
              ],

              // --- appearance ---
              if (theme != null) ...[
                const _SectionTitle('Appearance'),
                SegmentedButton<ThemeMode>(
                  showSelectedIcon: false,
                  segments: const [
                    ButtonSegment(
                      value: ThemeMode.system,
                      icon: Icon(Icons.brightness_auto_outlined),
                      label: Text('System'),
                    ),
                    ButtonSegment(
                      value: ThemeMode.light,
                      icon: Icon(Icons.light_mode_outlined),
                      label: Text('Light'),
                    ),
                    ButtonSegment(
                      value: ThemeMode.dark,
                      icon: Icon(Icons.dark_mode_outlined),
                      label: Text('Dark'),
                    ),
                  ],
                  selected: {theme.state},
                  onSelectionChanged: (selection) =>
                      theme.setMode(selection.first),
                ),
                const SizedBox(height: 16),
              ],

              // --- notifications ---
              const _SectionTitle('Notifications'),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Daily practice reminder'),
                subtitle: const Text(
                  'A gentle nudge once a day to keep the streak alive.',
                ),
                value: _reminderOn,
                onChanged: _setReminder,
              ),
              const SizedBox(height: 8),

              // --- account ---
              const _SectionTitle('Account'),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Icon(
                  user?.mfaEnabled == true
                      ? Icons.security
                      : Icons.security_outlined,
                ),
                title: const Text('Two-factor authentication'),
                subtitle: Text(
                  user?.mfaEnabled == true
                      ? 'Enabled on your account'
                      : 'Not enabled yet',
                ),
              ),
              const SizedBox(height: 16),
              FilledButton.tonalIcon(
                onPressed: () async {
                  final confirmed = await confirmAction(
                    context,
                    title: 'Sign out?',
                    message:
                        'You can sign back in anytime — progress saved on '
                        'this device stays here.',
                    confirmLabel: 'Sign out',
                  );
                  if (!confirmed || !context.mounted) return;
                  cubit.logout();
                },
                icon: const Icon(Icons.logout),
                label: const Text('Sign out'),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.title);

  final String title;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Text(
        title,
        style: Theme.of(context).textTheme.titleSmall?.copyWith(
              color: Theme.of(context).colorScheme.primary,
            ),
      ),
    );
  }
}

class _Chip extends StatelessWidget {
  const _Chip({required this.label, required this.positive});

  final String label;
  final bool positive;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final color = positive ? scheme.primary : scheme.onSurfaceVariant;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        style: Theme.of(context)
            .textTheme
            .labelSmall
            ?.copyWith(color: color, fontWeight: FontWeight.w600),
      ),
    );
  }
}
