import 'package:material_ui/material_ui.dart';
import 'package:mathtricks_app/app/shell/app_drawer.dart';
import 'package:go_router/go_router.dart';

/// The authenticated app frame (D-164): bottom navigation + drawer.
///
/// One shell wraps every top-level route; full-screen flows (practice,
/// node detail, auth) stay outside it on purpose. Pages keep their own
/// Scaffold — the shell's Scaffold owns the drawer and the bar.
class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.child});

  final Widget child;

  /// Tab paths — index order matches [NavigationBar] destinations.
  static const paths = [
    '/',
    '/categories',
    '/activity',
    '/rewards',
    '/profile',
  ];

  /// Which tab a path belongs to (node pages count as Browse).
  static int indexFor(String path) {
    if (path.startsWith('/categories') || path.startsWith('/node')) return 1;
    if (path.startsWith('/activity')) return 2;
    if (path.startsWith('/rewards')) return 3;
    if (path.startsWith('/profile')) return 4;
    return 0;
  }

  /// Opens the shell's drawer from a page-level AppBar button; null when
  /// no shell is above (minimal test harnesses mount pages bare).
  static VoidCallback? maybeOpenDrawer(BuildContext context) {
    return context
        .dependOnInheritedWidgetOfExactType<_ShellScope>()
        ?.openDrawer;
  }

  @override
  Widget build(BuildContext context) {
    final path = GoRouterState.of(context).uri.path;
    final index = indexFor(path);
    return _ShellScope(
      openDrawer: () {
        // The shell's own ScaffoldState — page scaffolds live below.
        context.findAncestorStateOfType<ScaffoldState>()?.openDrawer();
      },
      child: Scaffold(
        drawer: const AppDrawer(),
        body: child,
        bottomNavigationBar: NavigationBar(
          selectedIndex: index,
          onDestinationSelected: (i) => context.go(paths[i]),
          destinations: const [
            NavigationBarDestination(
              icon: Icon(Icons.home_outlined),
              selectedIcon: Icon(Icons.home),
              label: 'Home',
            ),
            NavigationBarDestination(
              icon: Icon(Icons.explore_outlined),
              selectedIcon: Icon(Icons.explore),
              label: 'Browse',
            ),
            NavigationBarDestination(
              icon: Icon(Icons.insights_outlined),
              selectedIcon: Icon(Icons.insights),
              label: 'Activity',
            ),
            NavigationBarDestination(
              icon: Icon(Icons.emoji_events_outlined),
              selectedIcon: Icon(Icons.emoji_events),
              label: 'Rewards',
            ),
            NavigationBarDestination(
              icon: Icon(Icons.person_outline),
              selectedIcon: Icon(Icons.person),
              label: 'Profile',
            ),
          ],
        ),
      ),
    );
  }
}

/// Hamburger for page-level AppBars (D-164). Renders nothing when no
/// shell is above the page — bare test harnesses mount pages alone.
class DrawerMenuButton extends StatelessWidget {
  const DrawerMenuButton({super.key});

  @override
  Widget build(BuildContext context) {
    final open = AppShell.maybeOpenDrawer(context);
    if (open == null) return const SizedBox.shrink();
    return IconButton(
      icon: const Icon(Icons.menu),
      tooltip: 'Menu',
      onPressed: open,
    );
  }
}

class _ShellScope extends InheritedWidget {
  const _ShellScope({
    required this.openDrawer,
    required super.child,
  });

  final VoidCallback openDrawer;

  @override
  bool updateShouldNotify(_ShellScope oldWidget) => false;
}
