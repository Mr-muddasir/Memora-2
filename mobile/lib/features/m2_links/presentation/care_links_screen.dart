import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/errors/app_failure.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/app_text_field.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/core/widgets/states.dart';
import 'package:memora/features/m1_auth/presentation/auth_controller.dart';
import 'package:memora/features/m2_links/domain/care_link_models.dart';
import 'package:memora/features/m2_links/presentation/care_links_controller.dart';

/// S-20 Care Links screen (DESIGN.md §8, FR-M2-01..10).
/// Implements all 5 required UI states: loading skeleton, empty, error, offline, success.
class CareLinksScreen extends ConsumerStatefulWidget {
  const new({super.key});

  @override
  ConsumerState<CareLinksScreen> createState() => _CareLinksScreenState();
}

class _CareLinksScreenState extends ConsumerState<CareLinksScreen> {
  final _patientEmail = TextEditingController();
  String? _emailError;

  @override
  void initState() {
    super.initState();
    unawaited(Future.microtask(() => ref.read(careLinksControllerProvider.notifier).load()));
  }

  @override
  void dispose() {
    _patientEmail.dispose();
    super.dispose();
  }

  /// Validates patient email and sends a care link invite (doctor/caretaker only).
  Future<void> _sendRequest() async {
    final email = _patientEmail.text.trim();
    setState(() => _emailError = email.contains('@') ? null : 'Enter a valid email address.');
    if (_emailError != null) return;
    final ok = await ref.read(careLinksControllerProvider.notifier).sendRequest(email);
    if (ok) _patientEmail.clear();
  }

  /// Shows a confirmation dialog before ending an active link or canceling a pending request.
  Future<void> _confirmEnd(CareLinkItem link, {required bool isCancel}) async {
    final confirmed = await ConfirmDialog.show(
      context,
      title: isCancel ? 'Cancel link request?' : 'End this care link?',
      message: isCancel
          ? 'The patient will no longer see this pending request.'
          : 'Access to patient data will stop immediately.',
      confirmLabel: isCancel ? 'Cancel request' : 'End link',
    );
    if (confirmed && mounted) {
      await ref.read(careLinksControllerProvider.notifier).endOrCancel(link.linkId);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final state = ref.watch(careLinksControllerProvider);
    final role = switch (auth.session) {
      AuthenticatedSession(:final role) => role,
      _ => UserRole.patient,
    };
    final pad = horizontalPaddingFor(windowClassOf(context));

    return Scaffold(
      appBar: AppBar(title: const Text('Care links')),
      body: SafeArea(
        child: _buildBody(context, state, role, pad),
      ),
    );
  }

  Widget _buildBody(
    BuildContext context,
    CareLinksState state,
    UserRole role,
    double pad,
  ) {
    // 1. Initial loading skeleton.
    if (state.loading && state.links.isEmpty) {
      return Padding(
        padding: EdgeInsets.all(pad),
        child: const ContentWidth(
          child: Column(
            children: [
              SkeletonBox(height: 110),
              SizedBox(height: MemoraSpacing.sm),
              SkeletonBox(height: 110),
            ],
          ),
        ),
      );
    }

    // 2. Full-screen error/offline fallback when no cached links exist.
    if (state.error != null && state.links.isEmpty) {
      return ErrorState(
        message: state.error!.message,
        isOffline: state.error is OfflineFailure,
        onRetry: () => ref.read(careLinksControllerProvider.notifier).load(),
      );
    }

    final isPatient = role == UserRole.patient;
    final pending = state.pending;
    final active = state.active;

    // 3. Pull-to-refresh list with optional invite form, pending requests, and active links.
    return RefreshIndicator(
      onRefresh: () => ref.read(careLinksControllerProvider.notifier).load(),
      child: ListView(
        padding: EdgeInsets.all(pad),
        children: [
          ContentWidth(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (state.bannerMessage != null) ...[
                  NoticeBanner(text: state.bannerMessage!),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                if (state.error != null) ...[
                  NoticeBanner(
                    text: state.error!.message,
                    variant: NoticeBannerVariant.disclaimer,
                  ),
                  const SizedBox(height: MemoraSpacing.md),
                ],
                if (!isPatient) ...[
                  _SendRequestCard(
                    controller: _patientEmail,
                    errorText: _emailError,
                    busy: state.busy,
                    onSend: _sendRequest,
                  ),
                  const SizedBox(height: MemoraSpacing.xl),
                ],
                if (pending.isEmpty && active.isEmpty)
                  EmptyState(
                    illustration: IllustrationName.emptyLinks,
                    title: 'No linked people yet.',
                    message: isPatient
                        ? 'When a doctor or caretaker sends you a link request, it will appear here.'
                        : "Send a link request using a patient's email address above.",
                  )
                else ...[
                  if (pending.isNotEmpty) ...[
                    Text(
                      isPatient ? 'Pending requests' : 'Sent requests',
                      style: context.textStyles.titleLarge,
                    ),
                    const SizedBox(height: MemoraSpacing.sm),
                    for (final link in pending) ...[
                      _PendingLinkCard(
                        link: link,
                        isPatient: isPatient,
                        busy: state.busy,
                        onAccept: () =>
                            ref.read(careLinksControllerProvider.notifier).accept(link.linkId),
                        onDecline: () =>
                            ref.read(careLinksControllerProvider.notifier).decline(link.linkId),
                        onCancel: () => _confirmEnd(link, isCancel: true),
                      ),
                      const SizedBox(height: MemoraSpacing.sm),
                    ],
                    const SizedBox(height: MemoraSpacing.md),
                  ],
                  if (active.isNotEmpty) ...[
                    Text('Active links', style: context.textStyles.titleLarge),
                    const SizedBox(height: MemoraSpacing.sm),
                    for (final link in active) ...[
                      _ActiveLinkCard(
                        link: link,
                        isPatient: isPatient,
                        busy: state.busy,
                        onEnd: () => _confirmEnd(link, isCancel: false),
                      ),
                      const SizedBox(height: MemoraSpacing.sm),
                    ],
                  ],
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Card shown to doctors and caretakers to invite a patient by email.
class _SendRequestCard extends StatelessWidget {
  const new({
    required this.controller,
    required this.errorText,
    required this.busy,
    required this.onSend,
  });

  final TextEditingController controller;
  final String? errorText;
  final bool busy;
  final VoidCallback onSend;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(MemoraSpacing.lg),
      decoration: BoxDecoration(
        color: context.colors.surface,
        borderRadius: BorderRadius.circular(MemoraRadii.card),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Link to a patient', style: context.textStyles.titleLarge),
          const SizedBox(height: MemoraSpacing.sm),
          AppTextField(
            label: 'Patient email address',
            controller: controller,
            errorText: errorText,
            hintText: 'anna@example.com',
            keyboardType: TextInputType.emailAddress,
          ),
          const SizedBox(height: MemoraSpacing.md),
          AppButton(
            label: busy ? 'Sending...' : 'Send request',
            icon: AppIconName.links,
            expand: true,
            onPressed: busy ? null : onSend,
          ),
        ],
      ),
    );
  }
}

/// Card for a pending link: patients see Accept/Decline + data visibility bullets;
/// doctors/caretakers see a Cancel button.
class _PendingLinkCard extends StatelessWidget {
  const new({
    required this.link,
    required this.isPatient,
    required this.busy,
    required this.onAccept,
    required this.onDecline,
    required this.onCancel,
  });

  final CareLinkItem link;
  final bool isPatient;
  final bool busy;
  final VoidCallback onAccept;
  final VoidCallback onDecline;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final roleColor =
        link.requesterRole == UserRole.doctor ? c.doctor : c.caretaker;
    final roleLabel =
        link.requesterRole == UserRole.doctor ? 'Doctor' : 'Caretaker';
    final displayName = isPatient ? link.memberName : link.patientName;

    return Container(
      padding: const EdgeInsets.all(MemoraSpacing.lg),
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(MemoraRadii.card),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(displayName, style: context.textStyles.titleLarge),
          const SizedBox(height: MemoraSpacing.xxs),
          Row(
            children: [
              Container(
                width: 10,
                height: 10,
                decoration: BoxDecoration(color: roleColor, shape: BoxShape.circle),
              ),
              const SizedBox(width: MemoraSpacing.xs),
              Text(
                '$roleLabel · Pending',
                style: context.textStyles.labelLarge?.copyWith(color: roleColor),
              ),
            ],
          ),
          if (isPatient && link.visibilitySummary.isNotEmpty) ...[
            const SizedBox(height: MemoraSpacing.sm),
            Text('If you accept, they will see:', style: context.textStyles.bodyMedium),
            const SizedBox(height: MemoraSpacing.xxs),
            for (final bullet in link.visibilitySummary)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Text('• $bullet', style: context.textStyles.bodyLarge),
              ),
          ],
          const SizedBox(height: MemoraSpacing.md),
          if (isPatient)
            Wrap(
              spacing: MemoraSpacing.sm,
              runSpacing: MemoraSpacing.sm,
              children: [
                AppButton(label: 'Accept', onPressed: busy ? null : onAccept),
                AppButton(
                  label: 'Decline',
                  variant: AppButtonVariant.secondary,
                  onPressed: busy ? null : onDecline,
                ),
              ],
            )
          else
            AppButton(
              label: 'Cancel',
              variant: AppButtonVariant.text,
              onPressed: busy ? null : onCancel,
            ),
        ],
      ),
    );
  }
}

/// Card for an active link showing the linked person's name, role, start time, and End link action.
class _ActiveLinkCard extends StatelessWidget {
  const new({
    required this.link,
    required this.isPatient,
    required this.busy,
    required this.onEnd,
  });

  final CareLinkItem link;
  final bool isPatient;
  final bool busy;
  final VoidCallback onEnd;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final displayName = isPatient ? link.memberName : link.patientName;
    final roleLabel = isPatient
        ? (link.requesterRole == UserRole.doctor ? 'Doctor' : 'Caretaker')
        : 'Patient';
    final since = DateFormat('EEE d MMM, h:mm a').format(
      (link.respondedAt ?? link.requestedAt).toLocal(),
    );

    return Container(
      padding: const EdgeInsets.all(MemoraSpacing.lg),
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(MemoraRadii.card),
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(displayName, style: context.textStyles.titleLarge),
                Text(
                  '$roleLabel · Active since $since',
                  style: context.textStyles.bodySmall,
                ),
              ],
            ),
          ),
          AppButton(
            label: 'End link',
            variant: AppButtonVariant.text,
            onPressed: busy ? null : onEnd,
          ),
        ],
      ),
    );
  }
}
