import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/app/theme/theme_cubit.dart';

/// Cycles system → light → dark (D-161).
///
/// flutter_bloc 9's `BlocProvider` exposes only `of` (which throws), so
/// the cubit is read through `AppScope.maybeOf` and passed to
/// `BlocBuilder` explicitly — the same pattern as
/// [OrganizationSwitcherAction]. With no scope (minimal test harnesses)
/// the button collapses to nothing rather than throwing.
class ThemeModeButton extends StatelessWidget {
  const ThemeModeButton({super.key});

  @override
  Widget build(BuildContext context) {
    final cubit = AppScope.maybeOf(context)?.theme;
    if (cubit == null) return const SizedBox.shrink();

    return BlocBuilder<ThemeCubit, ThemeMode>(
      bloc: cubit,
      builder: (context, mode) {
        final icon = switch (mode) {
          ThemeMode.system => Icons.brightness_auto_outlined,
          ThemeMode.light => Icons.light_mode_outlined,
          ThemeMode.dark => Icons.dark_mode_outlined,
        };
        return IconButton(
          tooltip: 'Theme (${mode.name})',
          onPressed: () => cubit.cycle(),
          icon: Icon(icon),
        );
      },
    );
  }
}
