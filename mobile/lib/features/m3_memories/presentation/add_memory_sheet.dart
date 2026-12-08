import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/tokens.dart';

/// Memory creation options presented in [AddMemorySheet].
enum AddMemoryChoice { textNote, voiceNote, photo, transcript }

/// S-06 Add Memory adaptive sheet (bottom sheet on compact, 480 dp dialog on medium/expanded).
class AddMemorySheet extends StatelessWidget {
  const new({super.key});

  /// Shows [AddMemorySheet] as a bottom sheet on compact screens or a dialog on larger windows.
  static Future<AddMemoryChoice?> show(BuildContext context) {
    final wClass = windowClassOf(context);
    if (wClass == WindowClass.compact) {
      return showModalBottomSheet<AddMemoryChoice>(
        context: context,
        backgroundColor: context.colors.surface,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(
            top: Radius.circular(MemoraRadii.button),
          ),
        ),
        builder: (_) => const AddMemorySheet(),
      );
    }
    return showDialog<AddMemoryChoice>(
      context: context,
      builder: (_) => Dialog(
        backgroundColor: context.colors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(MemoraRadii.button),
        ),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 480),
          child: const AddMemorySheet(),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(MemoraSpacing.xl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Add to Memora', style: context.textStyles.titleLarge),
            const SizedBox(height: MemoraSpacing.md),
            _ChoiceRow(
              icon: AppIconName.note,
              title: 'Text note',
              subtitle: 'Write down anything you want to remember.',
              onTap: () => Navigator.of(context).pop(AddMemoryChoice.textNote),
            ),
            const SizedBox(height: MemoraSpacing.sm),
            _ChoiceRow(
              icon: AppIconName.voice,
              title: 'Voice note',
              subtitle: 'Speak, we write it down. English only.',
              onTap: () => Navigator.of(context).pop(AddMemoryChoice.voiceNote),
            ),
            const SizedBox(height: MemoraSpacing.sm),
            _ChoiceRow(
              icon: AppIconName.camera,
              title: 'Photograph',
              subtitle: 'Save a photo of an item and where you put it.',
              onTap: () => Navigator.of(context).pop(AddMemoryChoice.photo),
            ),
            const SizedBox(height: MemoraSpacing.sm),
            _ChoiceRow(
              icon: AppIconName.transcript,
              title: 'Consultation transcript',
              subtitle: 'Paste text or choose a .txt file from a doctor visit.',
              onTap: () => Navigator.of(context).pop(AddMemoryChoice.transcript),
            ),
          ],
        ),
      ),
    );
  }
}

/// Single selectable option row inside [AddMemorySheet].
class _ChoiceRow extends StatelessWidget {
  const new({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });

  final AppIconName icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Material(
      color: c.paper,
      borderRadius: BorderRadius.circular(MemoraRadii.card),
      child: InkWell(
        borderRadius: BorderRadius.circular(MemoraRadii.card),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(MemoraSpacing.md),
          child: Row(
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: c.primarySoft,
                  borderRadius: BorderRadius.circular(MemoraRadii.small),
                ),
                child: Center(child: AppIcon(icon, size: 28, color: c.primary)),
              ),
              const SizedBox(width: MemoraSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: context.textStyles.bodyMedium),
                    const SizedBox(height: 2),
                    Text(
                      subtitle,
                      style: context.textStyles.bodySmall?.copyWith(color: c.inkSoft),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
