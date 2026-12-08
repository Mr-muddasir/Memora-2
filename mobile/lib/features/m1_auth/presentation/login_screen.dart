import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/app_text_field.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';

/// S-01 Welcome / Login screen.
///
/// Shows the Memora branding hero + email/password form. Adapts layout between
/// a single stacked column on phones and a 2-column card layout on tablets.
class LoginScreen extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _obscure = true;
  String? _emailError;
  String? _passwordError;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  /// Validates email/password locally first, then delegates login to [AuthController].
  /// On success, [GoRouter] automatically redirects to the user's role home.
  Future<void> _submit() async {
    final email = _email.text.trim();
    final password = _password.text;
    setState(() {
      _emailError = email.contains('@') ? null : 'Enter a valid email address.';
      _passwordError = password.isNotEmpty ? null : 'Enter your password.';
    });
    if (_emailError != null || _passwordError != null) return;

    await ref.read(authControllerProvider.notifier).login(
          email: email,
          password: password,
        );
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final wClass = windowClassOf(context);
    final pad = horizontalPaddingFor(wClass);

    // Hero section: welcome illustration, app title, and tagline.
    final hero = Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Illustration(
          IllustrationName.welcome,
          width: wClass == WindowClass.compact ? 200 : 280,
        ),
        const SizedBox(height: MemoraSpacing.md),
        Text('Memora', style: context.textStyles.displaySmall),
        const SizedBox(height: MemoraSpacing.xs),
        Text(
          'Find your things. Remember what matters.',
          style: context.textStyles.bodyLarge?.copyWith(color: context.colors.inkSoft),
          textAlign: TextAlign.center,
        ),
      ],
    );

    // Form section: optional error banner, email/password fields, and navigation buttons.
    final form = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (auth.error != null) ...[
          NoticeBanner(
            text: auth.error!.message,
            variant: NoticeBannerVariant.disclaimer,
          ),
          const SizedBox(height: MemoraSpacing.md),
        ],
        AppTextField(
          label: 'Email address',
          controller: _email,
          hintText: 'anna@example.com',
          errorText: _emailError,
          keyboardType: TextInputType.emailAddress,
          textInputAction: TextInputAction.next,
        ),
        const SizedBox(height: MemoraSpacing.md),
        AppTextField(
          label: 'Password',
          controller: _password,
          obscureText: _obscure,
          errorText: _passwordError,
          textInputAction: TextInputAction.done,
          suffix: TextButton(
            onPressed: () => setState(() => _obscure = !_obscure),
            child: Text(_obscure ? 'Show' : 'Hide'),
          ),
        ),
        const SizedBox(height: MemoraSpacing.xl),
        AppButton(
          label: auth.busy ? 'Logging in...' : 'Log in',
          expand: true,
          onPressed: auth.busy ? null : _submit,
        ),
        const SizedBox(height: MemoraSpacing.sm),
        AppButton(
          label: 'Create account',
          variant: AppButtonVariant.secondary,
          expand: true,
          onPressed: auth.busy ? null : () => context.go(AppRoutes.register),
        ),
        const SizedBox(height: MemoraSpacing.xs),
        AppButton(
          label: 'Forgot password',
          variant: AppButtonVariant.text,
          expand: true,
          onPressed: auth.busy ? null : () => context.go(AppRoutes.forgotPassword),
        ),
        const SizedBox(height: MemoraSpacing.sm),
        AppButton(
          label: 'Privacy and about Memora',
          variant: AppButtonVariant.text,
          expand: true,
          onPressed: () => context.push(AppRoutes.about),
        ),
      ],
    );

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: EdgeInsets.all(pad),
            child: wClass == WindowClass.compact
                ? ContentWidth(
                    maxWidth: 480,
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        hero,
                        const SizedBox(height: MemoraSpacing.xl),
                        form,
                      ],
                    ),
                  )
                : ContentWidth(
                    maxWidth: 960,
                    child: Row(
                      children: [
                        Expanded(child: hero),
                        const SizedBox(width: MemoraSpacing.xxl),
                        Expanded(
                          child: Container(
                            padding: const EdgeInsets.all(MemoraSpacing.xl),
                            decoration: BoxDecoration(
                              color: context.colors.surface,
                              borderRadius: BorderRadius.circular(MemoraRadii.card),
                            ),
                            child: form,
                          ),
                        ),
                      ],
                    ),
                  ),
          ),
        ),
      ),
    );
  }
}
