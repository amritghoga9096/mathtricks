import 'package:material_ui/material_ui.dart';

import 'package:mathtricks_app/app/di/app_scope.dart';

/// Where a reset link lands when it opens inside the app (Phase 16, D-062).
///
/// The link carries a one-time token, so the password is **not** changed
/// here: the web page it points at does that with the same backend rules,
/// and changing a password from a deep link would mean storing the token in
/// app state. Instead this screen explains the hand-off and offers the
/// browser, so someone who taps the mail on a phone is never stuck.
class ResetPasswordPage extends StatelessWidget {
  const ResetPasswordPage({super.key, this.token});

  /// Not rendered anywhere — only used to tell "link" from "manual" entry.
  final String? token;

  @override
  Widget build(BuildContext context) {
    final siteUrl = AppScope.of(context).publicSiteUrl;
    final hasToken = token != null && token!.isNotEmpty;

    return Scaffold(
      appBar: AppBar(title: const Text('Reset password')),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Icon(Icons.lock_reset, size: 48),
                const SizedBox(height: 16),
                Text(
                  hasToken
                      ? 'Finish this in your browser'
                      : 'Password resets happen on the web',
                  style: Theme.of(context).textTheme.headlineSmall,
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 12),
                Text(
                  hasToken
                      ? 'For your safety the new password is chosen on our '
                          'secure page, not inside the app. Open the reset '
                          'link from your email in a browser to continue.'
                      : 'Open the reset link from your email in a browser. '
                          'The link expires an hour after it was sent and '
                          'works once.',
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 24),
                SelectableText(
                  '$siteUrl/reset-password',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: () => Navigator.of(context).maybePop(),
                  child: const Text('Back to sign in'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
