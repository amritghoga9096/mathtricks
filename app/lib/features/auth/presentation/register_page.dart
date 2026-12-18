import 'package:material_ui/material_ui.dart';

import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mathtricks_app/app/di/app_scope.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_cubit.dart';
import 'package:mathtricks_app/features/auth/presentation/auth_state.dart';
import 'package:mathtricks_app/shared/widgets/brand_mark.dart';
import 'package:go_router/go_router.dart';

/// Registration against POST /api/v1/auth/register (Phase 4, D-042).
/// Success shows the server message (verification email) + a way back
/// to sign-in — no auto-login (D-043).
class RegisterPage extends StatefulWidget {
  const RegisterPage({super.key, this.auth});

  final AuthCubit? auth;

  @override
  State<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmController = TextEditingController();

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _confirmController.dispose();
    super.dispose();
  }

  Future<void> _submit(AuthCubit cubit) async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    await cubit.register(
      email: _emailController.text.trim(),
      password: _passwordController.text,
      displayName: _nameController.text.trim(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final cubit = widget.auth ?? AppScope.of(context).auth;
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
        final registered = state.notice != null;
        return Scaffold(
          appBar: AppBar(title: const Text('Create account')),
          body: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: registered
                    ? _RegistrationDone(message: state.notice!)
                    : Form(
                        key: _formKey,
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            const Center(
                              child: BrandMark(size: 48),
                            ).animate().fadeIn(duration: 300.ms),
                            const SizedBox(height: 20),
                            TextFormField(
                              controller: _nameController,
                              decoration: const InputDecoration(
                                labelText: 'Display name',
                              ),
                              validator: (value) {
                                final v = value?.trim() ?? '';
                                if (v.length < 2 || v.length > 80) {
                                  return '2–80 characters';
                                }
                                return null;
                              },
                            ),
                            const SizedBox(height: 16),
                            TextFormField(
                              controller: _emailController,
                              keyboardType: TextInputType.emailAddress,
                              decoration:
                                  const InputDecoration(labelText: 'Email'),
                              validator: (value) {
                                final v = value?.trim() ?? '';
                                if (v.isEmpty || !v.contains('@')) {
                                  return 'Enter a valid email';
                                }
                                return null;
                              },
                            ),
                            const SizedBox(height: 16),
                            TextFormField(
                              controller: _passwordController,
                              obscureText: true,
                              decoration: const InputDecoration(
                                labelText: 'Password',
                                helperText:
                                    'Min 12 chars, upper + lower + digit',
                              ),
                              validator: (value) {
                                final v = value ?? '';
                                if (v.length < 12) {
                                  return 'At least 12 characters';
                                }
                                if (!v.contains(RegExp(r'[A-Z]')) ||
                                    !v.contains(RegExp(r'[a-z]')) ||
                                    !v.contains(RegExp(r'[0-9]'))) {
                                  return 'Need upper, lower and a digit';
                                }
                                return null;
                              },
                            ),
                            const SizedBox(height: 16),
                            TextFormField(
                              controller: _confirmController,
                              obscureText: true,
                              decoration: const InputDecoration(
                                labelText: 'Confirm password',
                              ),
                              validator: (value) {
                                if (value != _passwordController.text) {
                                  return 'Passwords do not match';
                                }
                                return null;
                              },
                            ),
                            const SizedBox(height: 24),
                            FilledButton(
                              onPressed: state.submitting
                                  ? null
                                  : () => _submit(cubit),
                              child: state.submitting
                                  ? const SizedBox(
                                      height: 20,
                                      width: 20,
                                      child: CircularProgressIndicator(
                                        strokeWidth: 2,
                                      ),
                                    )
                                  : const Text('Create account'),
                            ),
                            const SizedBox(height: 16),
                            TextButton(
                              onPressed: () => context.go('/login'),
                              child: const Text(
                                'I already have an account',
                              ),
                            ),
                          ],
                        ),
                      ),
              ),
            ),
          ),
        );
      },
    );
  }
}

class _RegistrationDone extends StatelessWidget {
  const _RegistrationDone({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        const Icon(Icons.mark_email_read_outlined, size: 48),
        const SizedBox(height: 16),
        Text(message, textAlign: TextAlign.center),
        const SizedBox(height: 24),
        FilledButton(
          onPressed: () => context.go('/login'),
          child: const Text('Go to sign in'),
        ),
        const SizedBox(height: 8),
        // Didn't arrive? The verify screen can mail a fresh link.
        TextButton(
          onPressed: () => context.go('/verify-email'),
          child: const Text('Resend verification email'),
        ),
      ],
    );
  }
}
