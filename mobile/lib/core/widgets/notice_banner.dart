import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/theme/tokens.dart';

/// Visual tone for [NoticeBanner]: soft primary accent for tips/notices, or neutral surface for disclaimers.
enum NoticeBannerVariant { info, disclaimer }

/// Full-width calm banner used for AI answer notices, medical disclaimers,
/// error alerts, and pending care-link notifications.
class NoticeBanner extends StatelessWidget {
  const new({
    required this.text,
    super.key,
    this.variant = NoticeBannerVariant.info,
    this.icon = AppIconName.info,
    this.action,
  });

  final String text;
  final NoticeBannerVariant variant;
  final AppIconName icon;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final bg = variant == NoticeBannerVariant.info ? c.primarySoft : c.surfaceAlt;
    final fg = variant == NoticeBannerVariant.info ? c.onPrimarySoft : c.ink;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(MemoraSpacing.md),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(MemoraSpacing.md),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(top: 2),
            child: AppIcon(icon, size: 22, color: fg),
          ),
          const SizedBox(width: MemoraSpacing.sm),
          Expanded(
            child: Text(
              text,
              style: context.textStyles.bodyLarge?.copyWith(color: fg),
            ),
          ),
          if (action != null) ...[
            const SizedBox(width: MemoraSpacing.sm),
            action!,
          ],
        ],
      ),
    );
  }
}
