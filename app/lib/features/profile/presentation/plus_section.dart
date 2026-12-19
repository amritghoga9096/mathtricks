import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/core/payments/checkout_service.dart';
import 'package:mathtricks_app/core/branding/brand.dart';

/// "Plus plan" card on the profile (D-171b).
///
/// Free learners see the ₹99 upgrade → Razorpay sheet → verify flow;
/// Plus learners see their expiry. Renders nothing for guests (the
/// entitlement endpoint requires a session). Never throws — every
/// failure path lands in a dialog with a retryable message.
class PlusSection extends StatefulWidget {
  const PlusSection({super.key, required this.email});

  /// The signed-in user's email (prefill for checkout); null for guests.
  final String? email;

  @override
  State<PlusSection> createState() => _PlusSectionState();
}

class _PlusSectionState extends State<PlusSection> {
  bool _fetched = false;
  bool _busy = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_fetched) return;
    _fetched = true;
    final scope = AppScope.maybeOf(context);
    if (scope == null) return;
    CheckoutService.fetchPremium(scope.api).then((premium) {
      if (mounted && premium) setState(() {});
    });
  }

  Future<void> _upgrade(AppScope scope) async {
    if (_busy) return;
    setState(() => _busy = true);
    final message = await CheckoutService.upgrade(
      api: scope.api,
      email: widget.email,
    );
    if (!mounted) return;
    setState(() => _busy = false);
    if (message == null) {
      await _showResult(
        title: 'Plus is active 🎉',
        body: 'Ad-free practice is on for the next 30 days. '
            'Thank you for supporting ${Brand.instance.name}!',
      );
      setState(() {});
    } else {
      await _showResult(title: 'Upgrade', body: message);
    }
  }

  Future<void> _showResult({required String title, required String body}) {
    return showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(title),
        content: Text(body),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: const Text('OK'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final scope = AppScope.maybeOf(context);
    if (scope == null) return const SizedBox.shrink();
    final scheme = Theme.of(context).colorScheme;
    final premium = CheckoutService.premium == true;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: premium
            ? scheme.primaryContainer
            : scheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: premium
              ? scheme.primary.withValues(alpha: 0.4)
              : scheme.outlineVariant.withValues(alpha: 0.6),
        ),
      ),
      child: Row(
        children: [
          Icon(
            premium ? Icons.verified : Icons.workspace_premium,
            size: 36,
            color: premium ? scheme.primary : scheme.tertiary,
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  premium ? 'Plus active' : '${Brand.instance.name} Plus',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 2),
                Text(
                  premium
                      ? _expiryLine()
                      : '₹99 / month — ad-free practice and everything unlockable.',
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                        color: scheme.onSurfaceVariant,
                      ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          if (!premium)
            FilledButton(
              onPressed: _busy ? null : () => _upgrade(scope),
              child: _busy
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Upgrade'),
            ),
        ],
      ),
    );
  }

  String _expiryLine() {
    final until = CheckoutService.premiumUntil;
    if (until == null) return 'Thanks for supporting ${Brand.instance.name}!';
    final y = until.year.toString().padLeft(4, '0');
    final m = until.month.toString().padLeft(2, '0');
    final d = until.day.toString().padLeft(2, '0');
    return 'Renews on $y-$m-$d · ad-free practice on.';
  }
}
