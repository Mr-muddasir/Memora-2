import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/routing/app_router.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/status_chip.dart';
import 'package:memora/features/m3_memories/domain/memory_models.dart';

/// Summary card representing a single memory item on Patient Home or Search Results.
///
/// Displays a leading type icon, memory type label, 2-line preview snippet,
/// formatted timestamp, optional author attribution (for consultation records),
/// and a [StatusChip] showing whether AI indexing is Processing, Ready, or Failed.
class MemoryCard extends StatelessWidget {
  const new({
    required this.memory,
    required this.onTap,
    super.key,
    this.onRetry,
    this.selected = false,
  });

  final MemoryItem memory;
  final VoidCallback onTap;
  final VoidCallback? onRetry;
  final bool selected;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final formattedDate = DateFormat('EEE d MMM, h:mm a').format(memory.createdAt.toLocal());
    final authorRoleLabel = memory.authorRole == UserRole.doctor ? 'Doctor' : 'Patient';

    return Material(
      color: c.surface,
      borderRadius: BorderRadius.circular(MemoraRadii.card),
      child: InkWell(
        borderRadius: BorderRadius.circular(MemoraRadii.card),
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.all(MemoraSpacing.md),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(MemoraRadii.card),
            border: selected ? Border.all(color: c.primary, width: 2) : null,
            boxShadow: [
              BoxShadow(
                color: c.ink.withValues(alpha: 0.06),
                blurRadius: 3,
                offset: const Offset(0, 1),
              ),
            ],
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      color: c.primarySoft,
                      borderRadius: BorderRadius.circular(MemoraRadii.small),
                    ),
                    child: Center(
                      child: AppIcon(memory.kind.icon, color: c.primary),
                    ),
                  ),
                  const SizedBox(width: MemoraSpacing.sm),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          memory.kind.label,
                          style: context.textStyles.bodyMedium,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                        if (memory.preview.isNotEmpty) ...[
                          const SizedBox(height: MemoraSpacing.xxs),
                          Text(
                            memory.preview,
                            style: context.textStyles.bodyLarge?.copyWith(color: c.inkSoft),
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: MemoraSpacing.sm),
              Wrap(
                spacing: MemoraSpacing.sm,
                runSpacing: MemoraSpacing.xs,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  Text(formattedDate, style: context.textStyles.bodySmall),
                  if (memory.kind.isConsultationRecord && memory.authorName.isNotEmpty)
                    Text(
                      '· ${memory.authorName} ($authorRoleLabel)',
                      style: context.textStyles.bodySmall,
                    ),
                  StatusChip(status: memory.status, onRetry: onRetry),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
