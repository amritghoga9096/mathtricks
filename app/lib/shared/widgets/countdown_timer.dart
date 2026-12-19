import 'dart:async';
import 'dart:ui' show FontFeature;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// Per-question countdown with audio ticks (D-169).
///
/// Shows a thin progress bar + mm:ss; plays a soft system click on each
/// of the last five seconds and fires [onExpire] at zero (the host then
/// auto-submits). Pure Flutter + `SystemSound` — no audio packages.
class CountdownTimerBar extends StatefulWidget {
  const CountdownTimerBar({
    super.key,
    required this.seconds,
    required this.onExpire,
  });

  final int seconds;
  final VoidCallback onExpire;

  @override
  State<CountdownTimerBar> createState() => _CountdownTimerBarState();
}

class _CountdownTimerBarState extends State<CountdownTimerBar> {
  late int _remaining;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _remaining = widget.seconds;
    _timer = Timer.periodic(const Duration(seconds: 1), _tick);
  }

  void _tick(Timer timer) {
    if (!mounted) {
      timer.cancel();
      return;
    }
    setState(() => _remaining -= 1);
    if (_remaining <= 0) {
      timer.cancel();
      widget.onExpire();
    } else if (_remaining <= 5) {
      // Soft tick for the final stretch; silent before that.
      unawaited(SystemSound.play(SystemSoundType.click));
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  String get _label {
    final m = _remaining ~/ 60;
    final s = _remaining % 60;
    return '$m:${s.toString().padLeft(2, '0')}';
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final urgent = _remaining <= 10;
    final total = widget.seconds <= 0 ? 1 : widget.seconds;
    return Row(
      children: [
        Icon(
          Icons.timer_outlined,
          size: 16,
          color: urgent ? scheme.error : scheme.onSurfaceVariant,
        ),
        const SizedBox(width: 8),
        Expanded(
          child: ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: (_remaining / total).clamp(0.0, 1.0),
              minHeight: 6,
              backgroundColor: scheme.surfaceContainerHighest,
              color: urgent ? scheme.error : scheme.primary,
            ),
          ),
        ),
        const SizedBox(width: 8),
        SizedBox(
          width: 44,
          child: Text(
            _label,
            textAlign: TextAlign.end,
            style: Theme.of(context).textTheme.labelMedium?.copyWith(
                  color: urgent ? scheme.error : scheme.onSurfaceVariant,
                  fontFeatures: const [FontFeature.tabularFigures()],
                  fontWeight: urgent ? FontWeight.w700 : FontWeight.w500,
                ),
          ),
        ),
      ],
    );
  }
}
