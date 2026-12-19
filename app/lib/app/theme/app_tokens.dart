import 'package:material_ui/material_ui.dart';

/// Design tokens (SYSTEM_ARCHITECTURE §4.2) — consumed only through
/// [AppTokens] on ThemeExtension, never as raw literals in features.
@immutable
class AppTokens extends ThemeExtension<AppTokens> {
  const AppTokens({
    required this.spacingXs,
    required this.spacingSm,
    required this.spacingMd,
    required this.spacingLg,
    required this.spacingXl,
    required this.radiusSm,
    required this.radiusMd,
    required this.radiusLg,
  });

  final double spacingXs; // 4
  final double spacingSm; // 8
  final double spacingMd; // 16
  final double spacingLg; // 24
  final double spacingXl; // 32
  final double radiusSm; // 8
  final double radiusMd; // 12
  final double radiusLg; // 20

  static const light = AppTokens(
    spacingXs: 4,
    spacingSm: 8,
    spacingMd: 16,
    spacingLg: 24,
    spacingXl: 32,
    radiusSm: 8,
    radiusMd: 12,
    radiusLg: 20,
  );

  static const dark = light; // geometry identical across schemes

  @override
  AppTokens copyWith({
    double? spacingXs,
    double? spacingSm,
    double? spacingMd,
    double? spacingLg,
    double? spacingXl,
    double? radiusSm,
    double? radiusMd,
    double? radiusLg,
  }) {
    return AppTokens(
      spacingXs: spacingXs ?? this.spacingXs,
      spacingSm: spacingSm ?? this.spacingSm,
      spacingMd: spacingMd ?? this.spacingMd,
      spacingLg: spacingLg ?? this.spacingLg,
      spacingXl: spacingXl ?? this.spacingXl,
      radiusSm: radiusSm ?? this.radiusSm,
      radiusMd: radiusMd ?? this.radiusMd,
      radiusLg: radiusLg ?? this.radiusLg,
    );
  }

  @override
  AppTokens lerp(ThemeExtension<AppTokens>? other, double t) {
    if (other is! AppTokens) return this;
    return AppTokens(
      spacingXs: spacingXs + (other.spacingXs - spacingXs) * t,
      spacingSm: spacingSm + (other.spacingSm - spacingSm) * t,
      spacingMd: spacingMd + (other.spacingMd - spacingMd) * t,
      spacingLg: spacingLg + (other.spacingLg - spacingLg) * t,
      spacingXl: spacingXl + (other.spacingXl - spacingXl) * t,
      radiusSm: radiusSm + (other.radiusSm - radiusSm) * t,
      radiusMd: radiusMd + (other.radiusMd - radiusMd) * t,
      radiusLg: radiusLg + (other.radiusLg - radiusLg) * t,
    );
  }
}

/// Semantic colors (Material 3, seed-based).
abstract final class AppColors {
  static const seed = Color(0xFF3F51B5); // indigo — brand anchor
  static const violet = Color(0xFF7C4DFF); // brand gradient end (D-161)
  static const gold = Color(0xFFF9A825); // rewards / streak accents (D-161)
  static const offline = Color(0xFF9E9E9E);
  static const syncPending = Color(0xFFFFB300);
  static const success = Color(0xFF43A047);
  static const danger = Color(0xFFC62828);
}

/// Brand gradients (D-161). Features consume these through the theme or
/// these constants — never with ad-hoc color lists.
abstract final class AppGradients {
  static const brand = LinearGradient(
    colors: [AppColors.seed, AppColors.violet],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );
}
