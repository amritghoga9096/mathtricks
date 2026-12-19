import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mathtricks_app/app/theme/app_theme.dart';
import 'package:mathtricks_app/app/theme/app_tokens.dart';

void main() {
  group('AppTheme', () {
    test('light and dark disagree on brightness and surfaces', () {
      final light = AppTheme.light();
      final dark = AppTheme.dark();

      expect(light.brightness, Brightness.light);
      expect(dark.brightness, Brightness.dark);
      expect(light.colorScheme.surface, isNot(dark.colorScheme.surface));
      expect(light.useMaterial3, isTrue);
    });

    test('both schemes carry the token extension', () {
      expect(AppTheme.light().extension<AppTokens>(), isNotNull);
      expect(AppTheme.dark().extension<AppTokens>(), isNotNull);
    });

    test('component themes are wired for both schemes', () {
      for (final theme in [AppTheme.light(), AppTheme.dark()]) {
        expect(theme.filledButtonTheme.style, isNotNull);
        expect(theme.outlinedButtonTheme.style, isNotNull);
        expect(theme.textButtonTheme.style, isNotNull);
        expect(theme.inputDecorationTheme.filled, isTrue);
        expect(theme.cardTheme.shape, isNotNull);
        expect(theme.appBarTheme.centerTitle, isTrue);
        expect(theme.snackBarTheme.behavior, SnackBarBehavior.floating);
      }
    });

    test('brand palette exposes the gamification accents', () {
      expect(AppColors.gold, isNot(AppColors.seed));
      expect(AppGradients.brand.colors, contains(AppColors.violet));
    });
  });
}
