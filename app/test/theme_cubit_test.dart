import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mathtricks_app/app/theme/theme_cubit.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('ThemeCubit', () {
    test('defaults to system when nothing is stored', () async {
      SharedPreferences.setMockInitialValues({});
      final cubit = ThemeCubit(await SharedPreferences.getInstance());
      addTearDown(cubit.close);

      expect(cubit.state, ThemeMode.system);
    });

    test('falls back to system for an unknown stored value', () async {
      SharedPreferences.setMockInitialValues({'theme_mode': 'neon'});
      final cubit = ThemeCubit(await SharedPreferences.getInstance());
      addTearDown(cubit.close);

      expect(cubit.state, ThemeMode.system);
    });

    test('persists the selection across instances', () async {
      SharedPreferences.setMockInitialValues({});
      final first = ThemeCubit(await SharedPreferences.getInstance());
      await first.setMode(ThemeMode.dark);

      final second = ThemeCubit(await SharedPreferences.getInstance());
      addTearDown(first.close);
      addTearDown(second.close);

      expect(second.state, ThemeMode.dark);
    });

    test('cycles system → light → dark → system', () async {
      SharedPreferences.setMockInitialValues({});
      final cubit = ThemeCubit(await SharedPreferences.getInstance());
      addTearDown(cubit.close);

      await cubit.cycle(); // system → light
      expect(cubit.state, ThemeMode.light);
      await cubit.cycle(); // light → dark
      expect(cubit.state, ThemeMode.dark);
      await cubit.cycle(); // dark → system
      expect(cubit.state, ThemeMode.system);
    });
  });
}
