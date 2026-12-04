import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_spacing.dart';
import '../../core/theme/app_text_styles.dart';
import '../../core/utils/validators.dart';
import '../../providers/auth_provider.dart';
import '../widgets/app_button.dart';
import '../widgets/app_text_field.dart';

class AuthScreen extends ConsumerStatefulWidget {
  const AuthScreen({super.key});

  @override
  ConsumerState<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends ConsumerState<AuthScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmController = TextEditingController();
  final _invitationController = TextEditingController();
  bool _isRegistering = false;

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _confirmController.dispose();
    _invitationController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;

    final notifier = ref.read(authProvider.notifier);
    if (_isRegistering) {
      await notifier.register(
        fullName: _nameController.text,
        email: _emailController.text,
        password: _passwordController.text,
        confirmPassword: _confirmController.text,
        invitationCode: _invitationController.text,
      );
    } else {
      await notifier.login(_emailController.text, _passwordController.text);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authProvider);
    final bottomInset = MediaQuery.viewInsetsOf(context).bottom;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 480),
            child: SingleChildScrollView(
              padding: EdgeInsets.fromLTRB(
                AppSpacing.l,
                AppSpacing.xl,
                AppSpacing.l,
                AppSpacing.xl + bottomInset,
              ),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Align(
                      alignment: Alignment.centerLeft,
                      child: Container(
                        width: 58,
                        height: 58,
                        decoration: BoxDecoration(
                          color: AppColors.secondary,
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: const Icon(
                          Icons.cloud_done_rounded,
                          size: 30,
                          color: AppColors.primary,
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.xl),
                    Text(
                      _isRegistering
                          ? 'Make room for memories.'
                          : 'Welcome to FamDrive.',
                      style: AppTextStyles.display,
                    ),
                    const SizedBox(height: AppSpacing.s),
                    Text(
                      _isRegistering
                          ? 'Create your account and bring your family’s files together.'
                          : 'Your family’s photos, videos and files, all in one place.',
                      style: AppTextStyles.body.copyWith(
                        color: AppColors.secondaryText,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.xl),
                    if (_isRegistering) ...[
                      AppTextField(
                        key: const ValueKey('auth-name'),
                        label: 'Full name',
                        hint: 'Your name',
                        controller: _nameController,
                        validator: Validators.name,
                        prefixIcon: Icons.person_outline,
                        textInputAction: TextInputAction.next,
                      ),
                      const SizedBox(height: AppSpacing.m),
                    ],
                    AppTextField(
                      key: const ValueKey('auth-email'),
                      label: 'Email address',
                      hint: 'you@example.com',
                      controller: _emailController,
                      validator: Validators.email,
                      prefixIcon: Icons.mail_outline,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.next,
                    ),
                    const SizedBox(height: AppSpacing.m),
                    AppTextField(
                      key: const ValueKey('auth-password'),
                      label: 'Password',
                      hint: 'At least 8 characters',
                      controller: _passwordController,
                      validator: Validators.password,
                      prefixIcon: Icons.lock_outline,
                      obscureText: true,
                      textInputAction: _isRegistering
                          ? TextInputAction.next
                          : TextInputAction.done,
                      onFieldSubmitted: (_) {
                        if (!_isRegistering) _submit();
                      },
                    ),
                    if (_isRegistering) ...[
                      const SizedBox(height: AppSpacing.m),
                      AppTextField(
                        key: const ValueKey('auth-confirm-password'),
                        label: 'Confirm password',
                        hint: 'Enter your password again',
                        controller: _confirmController,
                        validator: (value) => Validators.confirmPassword(
                          value,
                          _passwordController.text,
                        ),
                        prefixIcon: Icons.lock_outline,
                        obscureText: true,
                        textInputAction: TextInputAction.next,
                      ),
                      const SizedBox(height: AppSpacing.m),
                      AppTextField(
                        key: const ValueKey('auth-invitation-code'),
                        label: 'Family invitation code',
                        hint: 'Optional',
                        controller: _invitationController,
                        prefixIcon: Icons.group_outlined,
                        textInputAction: TextInputAction.done,
                        onFieldSubmitted: (_) => _submit(),
                      ),
                    ],
                    if (auth.error != null) ...[
                      const SizedBox(height: AppSpacing.m),
                      Container(
                        padding: const EdgeInsets.all(AppSpacing.m),
                        decoration: BoxDecoration(
                          color: AppColors.error.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(
                            AppSpacing.buttonRadius,
                          ),
                        ),
                        child: Text(
                          auth.error!,
                          style: AppTextStyles.body.copyWith(
                            color: AppColors.error,
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: AppSpacing.l),
                    AppButton(
                      key: const ValueKey('auth-submit'),
                      label: _isRegistering ? 'Create account' : 'Sign in',
                      loading: auth.busy,
                      onPressed: _submit,
                      icon: _isRegistering
                          ? Icons.arrow_forward_rounded
                          : Icons.login_rounded,
                    ),
                    const SizedBox(height: AppSpacing.m),
                    Center(
                      child: TextButton(
                        onPressed: auth.busy
                            ? null
                            : () {
                                ref.read(authProvider.notifier).clearError();
                                setState(
                                  () => _isRegistering = !_isRegistering,
                                );
                              },
                        child: Text(
                          _isRegistering
                              ? 'Already have an account? Sign in'
                              : 'New to FamDrive? Create an account',
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
