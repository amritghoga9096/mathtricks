import 'package:flutter_animate/flutter_animate.dart';
import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/core/branding/brand.dart';
import 'package:mathtricks_app/shared/widgets/brand_logo.dart';

/// Shown while the stored session is being validated (auth status
/// `unknown` → router guard, D-042).
///
/// The mark entrance is one-shot (D-161) — never looping, so the
/// router's `pumpAndSettle` in tests still settles once the guard
/// resolves.
class SplashPage extends StatelessWidget {
  const SplashPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const BrandLogo(size: 64)
                .animate()
                .fadeIn(duration: 350.ms)
                .scale(
                  begin: const Offset(0.9, 0.9),
                  end: const Offset(1, 1),
                  duration: 450.ms,
                  curve: Curves.easeOutBack,
                ),
            const SizedBox(height: 24),
            const CircularProgressIndicator(),
            const SizedBox(height: 16),
            Text(brandNameOf(context)),
          ],
        ),
      ),
    );
  }
}
