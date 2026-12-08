import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/theme/tokens.dart';

/// Server-side AI/indexing processing status displayed on a memory card.
enum MemoryProcessingStatus { processing, ready, failed }

/// Processing / Ready / Failed chip (DESIGN.md §2.3, §7).
/// Uses icon + text; only Failed uses `error`.
class StatusChip extends StatelessWidget {
  const new({
    required this.status,
    super.key,
    this.onRetry,
  });

  final MemoryProcessingStatus status;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final (label, icon, fg) = switch (status) {
      MemoryProcessingStatus.processing => ('Processing', AppIconName.retry, c.inkSoft),
      MemoryProcessingStatus.ready => ('Ready', AppIconName.check, c.primary),
      MemoryProcessingStatus.failed => ('Failed', AppIconName.info, c.error),
    };

    return Wrap(
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: MemoraSpacing.xs,
      children: [
        Container(
          padding: const EdgeInsets.symmetric(
            horizontal: MemoraSpacing.sm,
            vertical: MemoraSpacing.xxs,
          ),
          decoration: BoxDecoration(
            color: c.surfaceAlt,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              AppIcon(icon, size: 16, color: fg),
              const SizedBox(width: MemoraSpacing.xxs),
              Text(label, style: context.textStyles.bodySmall?.copyWith(color: fg)),
            ],
          ),
        ),
        if (status == MemoryProcessingStatus.failed && onRetry != null)
          TextButton(
            onPressed: onRetry,
            style: const ButtonStyle(
              minimumSize: WidgetStatePropertyAll(
                Size(MemoraSpacing.minTouchTarget, MemoraSpacing.minTouchTarget),
              ),
            ),
            child: Text('Retry', style: context.textStyles.labelLarge?.copyWith(color: c.primary)),
          ),
      ],
    );
  }
}
