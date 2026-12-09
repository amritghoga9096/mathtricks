import 'package:material_ui/material_ui.dart';

import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';

/// Verifies an emailed token (Phase 16, D-062) and, when someone has no
/// token to hand, offers to resend the verification mail.
class VerifyEmailPage extends StatefulWidget {
  const VerifyEmailPage({super.key, this.token, this.auth});

  /// Token from the deep link. Null ⇒ show the resend form instead.
  final String? token;

  /// Injectable for widget tests; production reads AppScope.
  final AuthCubit? auth;

  @override
  State<VerifyEmailPage> createState() => _VerifyEmailPageState();
}

class _VerifyEmailPageState extends State<VerifyEmailPage> {
  final _formKey = GlobalKey<FormState>();
  final _emailController = TextEditingController();
  AuthCubit? _cubit;
  bool _autoRan = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_cubit != null) return;
    _cubit = widget.auth ?? AppScope.of(context).auth;
    // Auto-submit once when the page was opened from a link.
    final token = widget.token;
    if (token != null && token.isNotEmpty && !_autoRan) {
      _autoRan = true;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _cubit!.verifyEmail(token: token);
      });
    }
  }

  @override
  void dispose() {
    _emailController.dispose();
    super.dispose();
  }

  Future<void> _resend(AuthCubit cubit) async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    await cubit.resendVerification(email: _emailController.text.trim());
  }

  @override
  Widget build(BuildContext context) {
    final cubit = _cubit!;
    final hasToken = widget.token != null && widget.token!.isNotEmpty;
    return BlocConsumer<AuthCubit, AuthState>(
      bloc: cubit,
      listener: (context, state) {
        if (state.error != null) {
          ScaffoldMessenger.of(context)
            ..hideCurrentSnackBar()
            ..showSnackBar(SnackBar(content: Text(state.error!)));
        }
      },
      builder: (context, state) {
        return Scaffold(
          appBar: AppBar(title: const Text('Verify email')),
          body: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (state.submitting)
                      const Padding(
                        padding: EdgeInsets.only(bottom: 24),
                        child: Center(child: CircularProgressIndicator()),
                      ),
                    if (state.notice != null)
                      _resultView(context, state.notice!)
                    else if (hasToken)
                      _pendingView(context)
                    else
                      _resendForm(cubit, state),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _resultView(BuildContext context, String message) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Icon(Icons.verified_outlined, size: 48),
        const SizedBox(height: 16),
        Text(
          'Email verified',
          style: Theme.of(context).textTheme.headlineSmall,
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: 8),
        Text(message, textAlign: TextAlign.center),
        const SizedBox(height: 24),
        FilledButton(
          onPressed: () => context.go('/login'),
          child: const Text('Sign in'),
        ),
      ],
    );
  }

  Widget _pendingView(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          'Verifying your email…',
          style: Theme.of(context).textTheme.titleMedium,
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: 8),
        Text(
          'If this message stays, the link may have expired. Open the '
          'newest verification email, or request a fresh link below.',
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodySmall,
        ),
        const SizedBox(height: 24),
        TextButton(
          onPressed: () => context.go('/verify-email'),
          child: const Text('Request a new link'),
        ),
      ],
    );
  }

  Widget _resendForm(AuthCubit cubit, AuthState state) {
    return Form(
      key: _formKey,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Resend verification',
            style: Theme.of(context).textTheme.headlineSmall,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 8),
          const Text(
            'Enter your email and we will send a fresh verification link.',
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 24),
          TextFormField(
            controller: _emailController,
            keyboardType: TextInputType.emailAddress,
            autofillHints: const [AutofillHints.email],
            decoration: const InputDecoration(labelText: 'Email'),
            validator: (value) {
              final v = value?.trim() ?? '';
              if (v.isEmpty || !v.contains('@')) {
                return 'Enter a valid email';
              }
              return null;
            },
          ),
          const SizedBox(height: 24),
          FilledButton(
            onPressed: state.submitting ? null : () => _resend(cubit),
            child: const Text('Send verification link'),
          ),
          const SizedBox(height: 16),
          TextButton(
            onPressed: () => context.go('/login'),
            child: const Text('Back to sign in'),
          ),
        ],
      ),
    );
  }
}
