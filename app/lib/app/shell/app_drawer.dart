import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/theme/theme_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'package:mathtricks_app/shared/widgets/confirm_dialog.dart';
import 'package:mathtricks_app/shared/widgets/brand_mark.dart';
import 'package:go_router/go_router.dart';

/// Navigation drawer behind the shell's hamburger (D-164): identity
/// header, the same five tabs as the bottom bar, theme cycle, sign out.
class AppDrawer extends StatelessWidget {
  const AppDrawer({super.key});

  @override
  Widget build(BuildContext context) {
    final scope = AppScope.maybeOf(context);
    if (scope == null) return const Drawer(child: SizedBox.shrink());

    final path = GoRouterState.of(context).uri.path;
    final auth = scope.auth;
    final theme = scope.theme;

    return Drawer(
      child: SafeArea(
        child: BlocBuilder<AuthCubit, AuthState>(
          bloc: auth,
          builder: (context, state) {
            final user = state.user;
            return ListView(
              padding: EdgeInsets.zero,
              children: [
                Padding(
                  padding: const EdgeInsets.all(16),
                  child: Row(
                    children: [
                      const BrandMark(size: 44),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              user?.displayName ?? 'Guest',
                              style: Theme.of(context).textTheme.titleMedium,
                              overflow: TextOverflow.ellipsis,
                            ),
                            Text(
                              user?.email ?? 'Not signed in',
                              style: Theme.of(context)
                                  .textTheme
                                  .bodySmall
                                  ?.copyWith(
                                    color: Theme.of(context)
                                        .colorScheme
                                        .onSurfaceVariant,
                                  ),
                              overflow: TextOverflow.ellipsis,
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const Divider(height: 1),
                _DrawerTile(
                  icon: Icons.home_outlined,
                  selectedIcon: Icons.home,
                  label: 'Home',
                  path: '/',
                  currentPath: path,
                ),
                _DrawerTile(
                  icon: Icons.explore_outlined,
                  selectedIcon: Icons.explore,
                  label: 'Browse',
                  path: '/categories',
                  currentPath: path,
                ),
                _DrawerTile(
                  icon: Icons.insights_outlined,
                  selectedIcon: Icons.insights,
                  label: 'Activity',
                  path: '/activity',
                  currentPath: path,
                ),
                _DrawerTile(
                  icon: Icons.stairs,
                  selectedIcon: Icons.stairs,
                  label: 'Levels',
                  path: '/levels',
                  currentPath: path,
                ),
                _DrawerTile(
                  icon: Icons.emoji_events_outlined,
                  selectedIcon: Icons.emoji_events,
                  label: 'Rewards',
                  path: '/rewards',
                  currentPath: path,
                ),
                _DrawerTile(
                  icon: Icons.person_outline,
                  selectedIcon: Icons.person,
                  label: 'Profile',
                  path: '/profile',
                  currentPath: path,
                ),
                const Divider(height: 1),
                if (theme != null) _ThemeCycleTile(theme: theme),
                ListTile(
                  leading: const Icon(Icons.logout),
                  title: const Text('Sign out'),
                  onTap: () async {
                    final confirmed = await confirmAction(
                      context,
                      title: 'Sign out?',
                      message:
                          'You can sign back in anytime — progress saved on '
                          'this device stays here.',
                      confirmLabel: 'Sign out',
                    );
                    if (!confirmed || !context.mounted) return;
                    Navigator.pop(context);
                    auth.logout();
                  },
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _DrawerTile extends StatelessWidget {
  const _DrawerTile({
    required this.icon,
    required this.selectedIcon,
    required this.label,
    required this.path,
    required this.currentPath,
  });

  final IconData icon;
  final IconData selectedIcon;
  final String label;
  final String path;
  final String currentPath;

  @override
  Widget build(BuildContext context) {
    final selected = path == '/'
        ? currentPath == '/'
        : currentPath.startsWith(path);
    return ListTile(
      leading: Icon(selected ? selectedIcon : icon),
      title: Text(label),
      selected: selected,
      onTap: () {
        Navigator.pop(context);
        context.go(path);
      },
    );
  }
}

class _ThemeCycleTile extends StatelessWidget {
  const _ThemeCycleTile({required this.theme});

  final ThemeCubit theme;

  @override
  Widget build(BuildContext context) {
    return BlocBuilder<ThemeCubit, ThemeMode>(
      bloc: theme,
      builder: (context, mode) {
        final icon = switch (mode) {
          ThemeMode.system => Icons.brightness_auto_outlined,
          ThemeMode.light => Icons.light_mode_outlined,
          ThemeMode.dark => Icons.dark_mode_outlined,
        };
        final label = switch (mode) {
          ThemeMode.system => 'Theme: system',
          ThemeMode.light => 'Theme: light',
          ThemeMode.dark => 'Theme: dark',
        };
        return ListTile(
          leading: Icon(icon),
          title: Text(label),
          onTap: () => theme.cycle(),
        );
      },
    );
  }
}
