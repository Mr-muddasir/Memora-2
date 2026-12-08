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
import 'package:memora/core/widgets/states.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';

/// S-28 Profile screen (DESIGN.md §8, FR-M1-12/15/16/19/20).
class ProfileScreen extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends ConsumerState<ProfileScreen> {
  final _name = TextEditingController();
  final _email = TextEditingController();
  bool _editing = false;

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    super.dispose();
  }

  /// Populates edit fields with current values and reveals the inline edit form.
  void _startEditing(String currentName, String currentEmail) {
    _name.text = currentName;
    _email.text = currentEmail;
    setState(() => _editing = true);
  }

  /// Saves modified name/email via [AuthController] (only sends email if it actually changed).
  Future<void> _saveEdit(String currentEmail) async {
    final newName = _name.text.trim();
    final newEmail = _email.text.trim();
    final emailChanged = newEmail.isNotEmpty && newEmail != currentEmail;
    final ok = await ref.read(authControllerProvider.notifier).updateProfile(
          name: newName.isNotEmpty ? newName : null,
          email: emailChanged ? newEmail : null,
        );
    if (ok && mounted) {
      setState(() => _editing = false);
    }
  }

  /// Two-step confirmation flow before permanently deleting the user's account.
  Future<void> _confirmDelete() async {
    final step1 = await ConfirmDialog.show(
      context,
      title: 'Delete your account?',
      message:
          'All of your memories, health readings, reminders and care links will be permanently deleted.',
      confirmLabel: 'Continue',
    );
    if (!step1 || !mounted) return;

    final step2 = await ConfirmDialog.show(
      context,
      title: 'Confirm permanent deletion',
      message: 'This cannot be undone. Are you sure you want to delete your account?',
    );
    if (!step2 || !mounted) return;

    await ref.read(authControllerProvider.notifier).deleteAccount();
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final profile = auth.profile;
    final c = context.colors;
    final pad = horizontalPaddingFor(windowClassOf(context));

    final name = profile?.name ??
        switch (auth.session) {
          AuthenticatedSession(:final name) => name,
          _ => '',
        };
    final email = profile?.email ?? '';
    final role = profile?.role ??
        switch (auth.session) {
          AuthenticatedSession(:final role) => role,
          _ => UserRole.patient,
        };

    final roleColor = switch (role) {
      UserRole.patient => c.patient,
      UserRole.doctor => c.doctor,
      UserRole.caretaker => c.caretaker,
    };
    final roleName = switch (role) {
      UserRole.patient => 'Patient',
      UserRole.doctor => 'Doctor',
      UserRole.caretaker => 'Caretaker',
    };
    final initials = name.isNotEmpty
        ? name.trim().split(RegExp(r'\s+')).take(2).map((w) => w[0].toUpperCase()).join()
        : 'M';

    return Scaffold(
      appBar: AppBar(title: const Text('Profile')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: ContentWidth(
            maxWidth: 640,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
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
                // User identity summary card (initials avatar, name, email, and role badge).
                Container(
                  padding: const EdgeInsets.all(MemoraSpacing.lg),
                  decoration: BoxDecoration(
                    color: c.surface,
                    borderRadius: BorderRadius.circular(MemoraRadii.card),
                  ),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 28,
                        backgroundColor: roleColor,
                        child: Text(
                          initials,
                          style: context.textStyles.titleLarge?.copyWith(color: c.onPrimary),
                        ),
                      ),
                      const SizedBox(width: MemoraSpacing.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(name, style: context.textStyles.titleLarge),
                            if (email.isNotEmpty)
                              Text(
                                email,
                                style: context.textStyles.bodyLarge
                                    ?.copyWith(color: c.inkSoft),
                              ),
                            Text(
                              roleName,
                              style: context.textStyles.labelLarge
                                  ?.copyWith(color: roleColor),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: MemoraSpacing.xl),
                // Inline edit form when editing, or "Edit name or email" trigger button.
                if (_editing) ...[
                  AppTextField(label: 'Full name', controller: _name),
                  const SizedBox(height: MemoraSpacing.md),
                  AppTextField(
                    label: 'Email address',
                    controller: _email,
                    helperText: 'Changing your email requires verifying the new address.',
                    keyboardType: TextInputType.emailAddress,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                  Wrap(
                    spacing: MemoraSpacing.sm,
                    runSpacing: MemoraSpacing.sm,
                    children: [
                      AppButton(
                        label: auth.busy ? 'Saving...' : 'Save',
                        onPressed: auth.busy ? null : () => _saveEdit(email),
                      ),
                      AppButton(
                        label: 'Cancel',
                        variant: AppButtonVariant.text,
                        onPressed: () => setState(() => _editing = false),
                      ),
                    ],
                  ),
                ] else
                  AppButton(
                    label: 'Edit name or email',
                    variant: AppButtonVariant.secondary,
                    icon: AppIconName.edit,
                    expand: true,
                    onPressed: () => _startEditing(name, email),
                  ),
                const SizedBox(height: MemoraSpacing.md),
                // Navigation shortcuts (Care links, About/Privacy) and account actions (Log out, Delete).
                AppButton(
                  label: 'Care links',
                  variant: AppButtonVariant.secondary,
                  icon: AppIconName.links,
                  expand: true,
                  onPressed: () => context.push(AppRoutes.linksFor(role)),
                ),
                const SizedBox(height: MemoraSpacing.md),
                // Navigation shortcuts (Care links, About/Privacy) and account actions (Log out, Delete).
                AppButton(
                  label: 'About and privacy',
                  variant: AppButtonVariant.secondary,
                  icon: AppIconName.info,
                  expand: true,
                  onPressed: () => context.push(AppRoutes.about),
                ),
                const SizedBox(height: MemoraSpacing.xl),
                AppButton(
                  label: 'Log out',
                  variant: AppButtonVariant.text,
                  icon: AppIconName.logout,
                  expand: true,
                  onPressed: auth.busy
                      ? null
                      : () => ref.read(authControllerProvider.notifier).logout(),
                ),
                const SizedBox(height: MemoraSpacing.sm),
                AppButton(
                  label: 'Delete account',
                  variant: AppButtonVariant.destructive,
                  icon: AppIconName.trash,
                  expand: true,
                  onPressed: auth.busy ? null : _confirmDelete,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// S-29 About & Privacy screen.
///
/// Displays static plain-English banners for the medical disclaimer, AI accuracy
/// notice, notification reliability note, and data-sharing privacy notice.
class AboutScreen extends StatelessWidget {
  const new({super.key});

  @override
  Widget build(BuildContext context) {
    final pad = horizontalPaddingFor(windowClassOf(context));
    return Scaffold(
      appBar: AppBar(title: const Text('About Memora')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(pad),
          child: const ContentWidth(
            maxWidth: 640,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                NoticeBanner(
                  icon: AppIconName.shield,
                  variant: NoticeBannerVariant.disclaimer,
                  text:
                      'Memora does not diagnose or treat any medical condition and gives no medical advice. '
                      'It only stores and finds text and readings that were saved.',
                ),
                SizedBox(height: MemoraSpacing.md),
                NoticeBanner(
                  text:
                      'AI components can make mistakes. Every answer and detected item shows its source so you can check it.',
                ),
                SizedBox(height: MemoraSpacing.md),
                NoticeBanner(
                  icon: AppIconName.bell,
                  text:
                      'Reminders depend on your phone notification settings and battery settings.',
                ),
                SizedBox(height: MemoraSpacing.md),
                NoticeBanner(
                  icon: AppIconName.shield,
                  text:
                      'Privacy notice: photos, voice recordings and text are processed on a server by AI components. '
                      "Doctors and caretakers can see a patient's data only after the patient accepts a link. "
                      'Questions about consultation records are processed by an external language service.',
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
