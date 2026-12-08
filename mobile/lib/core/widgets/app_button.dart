import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/theme/tokens.dart';

/// Visual hierarchy variants for [AppButton] (primary solid, soft secondary, flat text, or red-bordered destructive).
enum AppButtonVariant { primary, secondary, text, destructive }

/// Reusable accessible button used across all screens.
///
/// Guarantees at least a 48 dp touch target (56 dp for primary/secondary/destructive),
/// supports an optional leading icon, and can expand to full width (`expand: true`).
class AppButton extends StatelessWidget {
  const new({
    required this.label,
    required this.onPressed,
    super.key,
    this.variant = AppButtonVariant.primary,
    this.icon,
    this.expand = false,
  });

  final String label;
  final VoidCallback? onPressed;
  final AppButtonVariant variant;
  final AppIconName? icon;
  final bool expand;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    // Text buttons use 48 dp min height; action buttons use a taller 56 dp target for easier tapping.
    final minHeight = variant == AppButtonVariant.text
        ? MemoraSpacing.minTouchTarget
        : MemoraSpacing.primaryButtonHeight;

    // Resolve background, foreground, and border based on the chosen button variant.
    final (bg, fg, side) = switch (variant) {
      AppButtonVariant.primary => (c.primary, c.onPrimary, BorderSide.none),
      AppButtonVariant.secondary => (c.primarySoft, c.onPrimarySoft, BorderSide.none),
      AppButtonVariant.text => (Colors.transparent, c.primary, BorderSide.none),
      AppButtonVariant.destructive => (c.surface, c.error, BorderSide(color: c.error, width: 1.5)),
    };

    final child = Row(
      mainAxisSize: expand ? MainAxisSize.max : MainAxisSize.min,
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        if (icon != null) ...[
          AppIcon(icon!, color: fg),
          const SizedBox(width: MemoraSpacing.xs),
        ],
        Flexible(
          child: Text(
            label,
            style: context.textStyles.labelLarge?.copyWith(color: fg),
            textAlign: TextAlign.center,
          ),
        ),
      ],
    );

    final style = ButtonStyle(
      minimumSize: WidgetStatePropertyAll(
        Size(expand ? double.infinity : 120, minHeight),
      ),
      padding: const WidgetStatePropertyAll(
        EdgeInsets.symmetric(horizontal: MemoraSpacing.xl, vertical: MemoraSpacing.sm),
      ),
      backgroundColor: WidgetStateProperty.resolveWith((states) {
        if (states.contains(WidgetState.disabled)) {
          return bg == Colors.transparent ? Colors.transparent : bg.withValues(alpha: 0.38);
        }
        return bg;
      }),
      foregroundColor: WidgetStatePropertyAll(fg),
      elevation: const WidgetStatePropertyAll(0),
      shape: WidgetStatePropertyAll(
        RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(MemoraRadii.button),
          side: side,
        ),
      ),
    );

    return ElevatedButton(onPressed: onPressed, style: style, child: child);
  }
}

/// Circular icon-only button used for toolbar actions, mic buttons, and password visibility toggles.
///
/// Enforces a minimum 48x48 dp touch target and attaches a screen-reader [semanticLabel].
class AppIconButton extends StatelessWidget {
  const new({
    required this.icon,
    required this.semanticLabel,
    required this.onPressed,
    super.key,
    this.size = 24,
    this.color,
    this.backgroundColor,
  });

  final AppIconName icon;
  final String semanticLabel;
  final VoidCallback? onPressed;
  final double size;
  final Color? color;
  final Color? backgroundColor;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      button: true,
      label: semanticLabel,
      child: Material(
        color: backgroundColor ?? Colors.transparent,
        shape: const CircleBorder(),
        child: InkWell(
          customBorder: const CircleBorder(),
          onTap: onPressed,
          child: ConstrainedBox(
            constraints: const BoxConstraints(
              minWidth: MemoraSpacing.minTouchTarget,
              minHeight: MemoraSpacing.minTouchTarget,
            ),
            child: Center(
              child: AppIcon(icon, size: size, color: color ?? c.ink),
            ),
          ),
        ),
      ),
    );
  }
}
