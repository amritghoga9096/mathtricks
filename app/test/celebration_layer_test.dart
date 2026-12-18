import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mathtricks_app/shared/widgets/celebration_layer.dart';

void main() {
  testWidgets('builds, fires and settles without throwing', (tester) async {
    late BuildContext ctx;
    await tester.pumpWidget(
      MaterialApp(
        home: CelebrationLayer(
          child: Scaffold(
            body: Builder(
              builder: (context) {
                ctx = context;
                return const SizedBox.expand();
              },
            ),
          ),
        ),
      ),
    );

    // Fire through the inherited scope, then let the burst run out —
    // the layer's animation is finite, so settling is expected.
    CelebrationLayer.of(ctx).fire();
    await tester.pump(const Duration(milliseconds: 100));
    await tester.pump(const Duration(seconds: 2));

    expect(tester.takeException(), isNull);
  });

  testWidgets('autofire bursts once on mount', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: CelebrationLayer(
          autofire: true,
          child: Scaffold(body: SizedBox.expand()),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 100));
    await tester.pump(const Duration(seconds: 2));

    expect(tester.takeException(), isNull);
  });
}
