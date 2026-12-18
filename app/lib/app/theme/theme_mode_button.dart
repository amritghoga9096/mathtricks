import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/theme/theme_cubit.dart';

/// Cycles system → light → dark (D-161).
///
/// Renders inert when no [ThemeCubit] is provided — minimal test
/// harnesses build their pages bare, and an absent provider must not
/// throw from an AppBar action.
class ThemeModeButton extends StatelessWidget {
  const ThemeModeButton({super.key});

  @override
  Widget build(BuildContext context) {
    final cubit = BlocProvider.maybeOf<ThemeCubit>(context);
    final mode = cubit?.state ?? ThemeMode.system;
    final icon = switch (mode) {
      ThemeMode.system => Icons.brightness_auto_outlined,
      ThemeMode.light => Icons.light_mode_outlined,
      ThemeMode.dark => Icons.dark_mode_outlined,
    };
    return IconButton(
      tooltip: 'Theme (${mode.name})',
      onPressed: cubit == null ? null : () => cubit.cycle(),
      icon: Icon(icon),
    );
  }
}
