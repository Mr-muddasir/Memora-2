import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';

/// 60 dp tall search bar with microphone button on the right (DESIGN.md §7, NFR-USAB-04).
/// Always the first element on Patient Home (S-05).
class SearchBarWithMic extends StatelessWidget {
  const new({
    required this.onSubmitted,
    required this.onMicTap,
    super.key,
    this.controller,
    this.hintText = 'Ask anything, e.g. Where are my keys?',
    this.readOnly = false,
    this.onTap,
  });

  final TextEditingController? controller;
  final ValueChanged<String> onSubmitted;
  final VoidCallback onMicTap;
  final String hintText;
  final bool readOnly;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      constraints: const BoxConstraints(minHeight: 60),
      padding: const EdgeInsets.only(left: MemoraSpacing.md, right: MemoraSpacing.xs),
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(MemoraRadii.search),
        boxShadow: [
          BoxShadow(
            color: c.ink.withValues(alpha: 0.08),
            blurRadius: 3,
            offset: const Offset(0, 1),
          ),
        ],
      ),
      child: Row(
        children: [
          AppIcon(AppIconName.search, color: c.inkSoft),
          const SizedBox(width: MemoraSpacing.sm),
          Expanded(
            child: TextField(
              controller: controller,
              readOnly: readOnly,
              onTap: onTap,
              onSubmitted: onSubmitted,
              textInputAction: TextInputAction.search,
              style: context.textStyles.bodyLarge,
              decoration: InputDecoration(
                border: InputBorder.none,
                hintText: hintText,
                hintStyle: context.textStyles.bodyLarge?.copyWith(color: c.inkSoft),
              ),
            ),
          ),
          AppIconButton(
            icon: AppIconName.mic,
            semanticLabel: 'Speak your search or question',
            color: c.primary,
            backgroundColor: c.primarySoft,
            onPressed: onMicTap,
          ),
        ],
      ),
    );
  }
}
