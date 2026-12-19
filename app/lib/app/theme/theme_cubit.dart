import 'package:bloc/bloc.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Which theme the app renders with (D-161).
///
/// `system` is the default; the choice is persisted so it survives a
/// restart. Kept in the app layer — theming is an application concern,
/// not a feature's.
class ThemeCubit extends Cubit<ThemeMode> {
  ThemeCubit(this._prefs) : super(readMode(_prefs));

  static const _storageKey = 'theme_mode';

  final SharedPreferences _prefs;

  /// Stored values map to a mode; anything absent or unknown falls back
  /// to following the system.
  static ThemeMode readMode(SharedPreferences prefs) {
    return switch (prefs.getString(_storageKey)) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };
  }

  Future<void> setMode(ThemeMode mode) async {
    emit(mode);
    await _prefs.setString(_storageKey, mode.name);
  }

  /// system → light → dark → system (the toggle button's cycle).
  Future<void> cycle() {
    return setMode(switch (state) {
      ThemeMode.system => ThemeMode.light,
      ThemeMode.light => ThemeMode.dark,
      ThemeMode.dark => ThemeMode.system,
    });
  }
}
