import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/app_text_field.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';

/// S-03 Verify Email screen shown while [AuthState.session] is [UnverifiedSession].
///
/// Reminds the user to click the link in their email and lets them resend it
/// or return to the login screen.
class VerifyEmailScreen extends ConsumerWidget {
  const new({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authControllerProvider);
    final email = switch (auth.session) {
      UnverifiedSession(:final email) => email,
      _ => '',
    };
    final pad = horizontalPaddingFor(windowClassOf(context));

    return Scaffold(
      appBar: AppBar(title: const Text('Verify your email')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            maxWidth: 480,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                NoticeBanner(
                  text:
                      'Please open the verification link sent to $email before logging in.',
                ),
                if (auth.infoMessage != null) ...[
                  const SizedBox(height: MemoraSpacing.md),
                  NoticeBanner(text: auth.infoMessage!),
                ],
                if (auth.error != null) ...[
                  const SizedBox(height: MemoraSpacing.md),
                  NoticeBanner(
                    text: auth.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                ],
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: auth.busy ? 'Sending...' : 'Send a new verification email',
                  expand: true,
                  onPressed: auth.busy || email.isEmpty
                      ? null
                      : () => ref
                          .read(authControllerProvider.notifier)
                          .resendVerification(email),
                ),
                const SizedBox(height: MemoraSpacing.sm),
                AppButton(
                  label: 'Back to log in',
                  variant: AppButtonVariant.text,
                  expand: true,
                  onPressed: () =>
                      ref.read(authControllerProvider.notifier).returnToLogin(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// S-04 Forgot Password screen.
///
/// Requests a password-reset email without revealing whether an account exists
/// for the entered address (prevents account enumeration).
class ForgotPasswordScreen extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends ConsumerState<ForgotPasswordScreen> {
  final _email = TextEditingController();
  String? _emailError;

  @override
  void dispose() {
    _email.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final email = _email.text.trim();
    setState(() => _emailError = email.contains('@') ? null : 'Enter a valid email address.');
    if (_emailError != null) return;
    await ref.read(authControllerProvider.notifier).requestPasswordReset(email);
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));

    return Scaffold(
      appBar: AppBar(
        title: const Text('Reset password'),
        leading: AppIconButton(
          icon: AppIconName.back,
          semanticLabel: 'Back to login',
          onPressed: () => ref.read(authControllerProvider.notifier).returnToLogin(),
        ),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            maxWidth: 480,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  'Enter the email address for your account. We will send a link to set a new password.',
                  style: context.textStyles.bodyLarge,
                ),
                const SizedBox(height: MemoraSpacing.xl),
                if (auth.infoMessage != null) ...[
                  NoticeBanner(text: auth.infoMessage!),
                  const SizedBox(height: MemoraSpacing.md),
                ],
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
                  errorText: _emailError,
                  keyboardType: TextInputType.emailAddress,
                ),
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: auth.busy ? 'Sending...' : 'Send reset link',
                  expand: true,
                  onPressed: auth.busy ? null : _submit,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
