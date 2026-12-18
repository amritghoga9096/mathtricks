import 'package:confetti/confetti.dart';
import 'package:material_ui/material_ui.dart';

/// One confetti burst layer per screen (D-161).
///
/// Wrap a subtree, then fire from anywhere below it with
/// `CelebrationLayer.of(context).fire()`. Set [autofire] for
/// "you just did X" moments — the burst plays once when the layer first
/// appears, or the first time the flag flips to true across a rebuild.
/// The particle animation is always finite, so widget tests that call
/// `pumpAndSettle` still terminate.
class CelebrationLayer extends StatefulWidget {
  const CelebrationLayer({
    super.key,
    required this.child,
    this.autofire = false,
  });

  final Widget child;
  final bool autofire;

  /// The layer's burst controller — call `.fire()` on it.
  static ConfettiController of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<
        _CelebrationScope>();
    assert(scope != null, 'No CelebrationLayer above this context');
    return scope!.controller;
  }

  @override
  State<CelebrationLayer> createState() => _CelebrationLayerState();
}

class _CelebrationLayerState extends State<CelebrationLayer> {
  late final ConfettiController _controller;
  bool _fired = false;

  @override
  void initState() {
    super.initState();
    _controller = ConfettiController(
      duration: const Duration(milliseconds: 1600),
    );
    if (widget.autofire) {
      _fired = true;
      _playAfterFrame();
    }
  }

  @override
  void didUpdateWidget(covariant CelebrationLayer oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!widget.autofire) {
      // Re-arm on the falling edge so the next rise bursts again
      // (e.g. a rewards refresh reloading the screen).
      _fired = false;
    } else if (!_fired) {
      _fired = true;
      _playAfterFrame();
    }
  }

  void _playAfterFrame() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _controller.play();
    });
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return _CelebrationScope(
      controller: _controller,
      child: Stack(
        fit: StackFit.expand,
        children: [
          widget.child,
          // Confetti never eats taps from the content beneath it.
          IgnorePointer(
            child: Align(
              alignment: Alignment.topCenter,
              child: ConfettiWidget(
                confettiController: _controller,
                blastDirectionality: BlastDirectionality.explosive,
                shouldLoop: false,
                emissionFrequency: 0.06,
                numberOfParticles: 18,
                gravity: 0.2,
                colors: const [
                  Colors.indigoAccent,
                  Colors.tealAccent,
                  Colors.amberAccent,
                  Colors.pinkAccent,
                  Colors.purpleAccent,
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// `fire()` reads the way the docs and call sites speak (D-161);
/// confetti's own API calls it `play()`.
extension ConfettiFire on ConfettiController {
  void fire() => play();
}

class _CelebrationScope extends InheritedWidget {
  const _CelebrationScope({
    required this.controller,
    required super.child,
  });

  final ConfettiController controller;

  @override
  bool updateShouldNotify(_CelebrationScope oldWidget) =>
      controller != oldWidget.controller;
}
