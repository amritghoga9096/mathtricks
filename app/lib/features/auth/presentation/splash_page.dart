import 'package:material_ui/material_ui.dart';

/// Shown while the stored session is being validated (auth status
/// `unknown` → router guard, D-042).
class SplashPage extends StatelessWidget {
  const SplashPage({super.key});

  @override
  Widget build(BuildContext context) {
    return const Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            CircularProgressIndicator(),
            SizedBox(height: 16),
            Text('MathTricks'),
          ],
        ),
      ),
    );
  }
}
