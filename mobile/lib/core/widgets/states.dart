import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';

/// Centered empty-state view with an illustration, heading, explanation, and optional CTA button.
///
/// Used when a list has no memories, no care links, or a search returns zero matches.
class EmptyState extends StatelessWidget {
  const new({
    required this.illustration,
    required this.title,
    required this.message,
    super.key,
    this.actionLabel,
    this.onAction,
  });

  final IllustrationName illustration;
  final String title;
  final String message;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(
          horizontal: MemoraSpacing.xl,
          vertical: MemoraSpacing.xxxl,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Illustration(illustration),
            const SizedBox(height: MemoraSpacing.xl),
            Text(title, style: context.textStyles.titleLarge, textAlign: TextAlign.center),
            const SizedBox(height: MemoraSpacing.xs),
            Text(
              message,
              style: context.textStyles.bodyLarge?.copyWith(color: context.colors.inkSoft),
              textAlign: TextAlign.center,
            ),
            if (actionLabel != null && onAction != null) ...[
              const SizedBox(height: MemoraSpacing.xl),
              AppButton(label: actionLabel!, onPressed: onAction),
            ],
          ],
        ),
      ),
    );
  }
}

/// Full-screen error or offline view built on [EmptyState] with a plain-English message and Retry button.
class ErrorState extends StatelessWidget {
  const new({
    required this.message,
    required this.onRetry,
    super.key,
    this.isOffline = false,
  });

  final String message;
  final VoidCallback onRetry;
  final bool isOffline;

  @override
  Widget build(BuildContext context) {
    return EmptyState(
      illustration: isOffline ? IllustrationName.offline : IllustrationName.errorGeneric,
      title: isOffline ? 'No internet connection' : 'Something went wrong',
      message: message,
      actionLabel: 'Retry',
      onAction: onRetry,
    );
  }
}

/// Confirmation modal shown before destructive actions (deleting a memory, revoking a care link, etc.).
class ConfirmDialog extends StatelessWidget {
  const new({
    required this.title,
    required this.message,
    super.key,
    this.confirmLabel = 'Delete',
    this.cancelLabel = 'Cancel',
  });

  final String title;
  final String message;
  final String confirmLabel;
  final String cancelLabel;

  /// Opens [ConfirmDialog] and resolves to `true` only when the user confirms.
  static Future<bool> show(
    BuildContext context, {
    required String title,
    required String message,
    String confirmLabel = 'Delete',
  }) async {
    final result = await showDialog<bool>(
      context: context,
      builder: (_) => ConfirmDialog(
        title: title,
        message: message,
        confirmLabel: confirmLabel,
      ),
    );
    return result ?? false;
  }

  @override
  Widget build(BuildContext context) {
    return Dialog(
      backgroundColor: context.colors.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(MemoraRadii.button),
      ),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 360),
        child: Padding(
          padding: const EdgeInsets.all(MemoraSpacing.xl),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(title, style: context.textStyles.titleLarge),
              const SizedBox(height: MemoraSpacing.sm),
              Text(message, style: context.textStyles.bodyLarge),
              const SizedBox(height: MemoraSpacing.xl),
              AppButton(
                label: confirmLabel,
                variant: AppButtonVariant.destructive,
                expand: true,
                onPressed: () => Navigator.of(context).pop(true),
              ),
              const SizedBox(height: MemoraSpacing.xs),
              AppButton(
                label: cancelLabel,
                variant: AppButtonVariant.text,
                expand: true,
                onPressed: () => Navigator.of(context).pop(false),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Soft pulsing placeholder block shown while lists or detail screens are loading.
///
/// Respects system "reduce motion" / disable animations settings.
class SkeletonBox extends StatefulWidget {
  const new({
    required this.height,
    super.key,
    this.width = double.infinity,
    this.radius = MemoraRadii.card,
  });

  final double height;
  final double width;
  final double radius;

  @override
  State<SkeletonBox> createState() => _SkeletonBoxState();
}

class _SkeletonBoxState extends State<SkeletonBox> with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1400),
    lowerBound: 0.6,
    upperBound: 1,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _controller
        ..stop()
        ..value = 1;
    } else if (!_controller.isAnimating) {
      _controller.repeat(reverse: true);
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return FadeTransition(
      opacity: _controller,
      child: Container(
        width: widget.width,
        height: widget.height,
        decoration: BoxDecoration(
          color: context.colors.surfaceAlt,
          borderRadius: BorderRadius.circular(widget.radius),
        ),
      ),
    );
  }
}
