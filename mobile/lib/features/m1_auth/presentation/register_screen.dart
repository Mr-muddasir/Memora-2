import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/app_text_field.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';

/// S-02 Register screen (FR-M1-01, FR-M1-05, FR-M1-10, FR-M1-17).
class RegisterScreen extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends ConsumerState<RegisterScreen> {
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  UserRole _role = UserRole.patient;
  bool _privacyAccepted = false;
  String? _validationError;

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  /// Validates inputs (name, email, 8+ char password, privacy consent) and submits registration.
  Future<void> _submit() async {
    final name = _name.text.trim();
    final email = _email.text.trim();
    final password = _password.text;

    String? error;
    if (name.isEmpty) {
      error = 'Enter your name.';
    } else if (!email.contains('@')) {
      error = 'Enter a valid email address.';
    } else if (password.length < 8) {
      error = 'Password must be at least 8 characters long.';
    } else if (!_privacyAccepted) {
      error = 'Please accept the privacy notice before creating an account.';
    }
    setState(() => _validationError = error);
    if (error != null) return;

    await ref.read(authControllerProvider.notifier).register(
          name: name,
          email: email,
          password: password,
          role: _role,
          privacyNoticeAccepted: _privacyAccepted,
        );
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final pad = horizontalPaddingFor(windowClassOf(context));

    return Scaffold(
      appBar: AppBar(
        title: const Text('Create account'),
        leading: AppIconButton(
          icon: AppIconName.back,
          semanticLabel: 'Back to login',
          onPressed: () => context.go(AppRoutes.login),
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
                // Inline validation or API error banner.
                if (_validationError != null || auth.error != null) ...[
                  NoticeBanner(
                    text: _validationError ?? auth.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                // Account details: name, email, and password.
                AppTextField(
                  label: 'Full name',
                  controller: _name,
                  hintText: 'Anna Smith',
                  textInputAction: TextInputAction.next,
                ),
                const SizedBox(height: MemoraSpacing.md),
                AppTextField(
                  label: 'Email address',
                  controller: _email,
                  hintText: 'anna@example.com',
                  keyboardType: TextInputType.emailAddress,
                  textInputAction: TextInputAction.next,
                ),
                const SizedBox(height: MemoraSpacing.md),
                AppTextField(
                  label: 'Password',
                  controller: _password,
                  obscureText: true,
                  helperText: 'At least 8 characters.',
                  textInputAction: TextInputAction.done,
                ),
                const SizedBox(height: MemoraSpacing.xl),
                // Role selector (permanent once registered).
                Text('Your role', style: context.textStyles.labelLarge),
                const SizedBox(height: MemoraSpacing.xxs),
                Text(
                  'Your role cannot be changed after registration.',
                  style: context.textStyles.bodySmall,
                ),
                const SizedBox(height: MemoraSpacing.sm),
                Wrap(
                  spacing: MemoraSpacing.xs,
                  runSpacing: MemoraSpacing.xs,
                  children: [
                    for (final role in UserRole.values)
                      ChoiceChip(
                        label: Text(_roleLabel(role)),
                        selected: _role == role,
                        onSelected: (_) => setState(() => _role = role),
                      ),
                  ],
                ),
                const SizedBox(height: MemoraSpacing.xl),
                // Mandatory privacy notice before account creation (FR-M1-17)
                const NoticeBanner(
                  icon: AppIconName.shield,
                  text:
                      'Photos, voice recordings and text are processed on a server by AI components. '
                      "Doctors and caretakers can see a patient's data only after the patient accepts a link. "
                      'Questions about consultation records are processed by an external language service.',
                ),
                const SizedBox(height: MemoraSpacing.sm),
                CheckboxListTile(
                  value: _privacyAccepted,
                  contentPadding: EdgeInsets.zero,
                  controlAffinity: ListTileControlAffinity.leading,
                  title: Text(
                    'I have read and agree to the privacy notice.',
                    style: context.textStyles.bodyLarge,
                  ),
                  onChanged: (v) => setState(() => _privacyAccepted = v ?? false),
                ),
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: auth.busy ? 'Creating account...' : 'Create account',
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

  static String _roleLabel(UserRole role) => switch (role) {
        UserRole.patient => 'Patient',
        UserRole.doctor => 'Doctor',
        UserRole.caretaker => 'Caretaker',
      };
}
