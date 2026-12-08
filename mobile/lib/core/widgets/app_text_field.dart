import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/theme/tokens.dart';

/// Standard labeled text input used across auth forms, memory editors, and invite dialogs.
///
/// Renders a clear label above the input box, a high-contrast 1.5 dp border
/// (2 dp when focused), and an inline error row with an info icon when [errorText] is set.
class AppTextField extends StatelessWidget {
  const new({
    required this.label,
    super.key,
    this.controller,
    this.hintText,
    this.helperText,
    this.errorText,
    this.obscureText = false,
    this.keyboardType,
    this.textInputAction,
    this.onChanged,
    this.suffix,
    this.maxLines = 1,
  });

  final String label;
  final TextEditingController? controller;
  final String? hintText;
  final String? helperText;
  final String? errorText;
  final bool obscureText;
  final TextInputType? keyboardType;
  final TextInputAction? textInputAction;
  final ValueChanged<String>? onChanged;
  final Widget? suffix;
  final int maxLines;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final hasError = errorText != null && errorText!.isNotEmpty;
    final borderRadius = BorderRadius.circular(MemoraRadii.small);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: context.textStyles.labelLarge),
        const SizedBox(height: MemoraSpacing.xs),
        TextField(
          controller: controller,
          obscureText: obscureText,
          keyboardType: keyboardType,
          textInputAction: textInputAction,
          onChanged: onChanged,
          maxLines: obscureText ? 1 : maxLines,
          style: context.textStyles.bodyLarge,
          decoration: InputDecoration(
            filled: true,
            fillColor: c.surface,
            hintText: hintText,
            hintStyle: context.textStyles.bodyLarge?.copyWith(color: c.inkSoft),
            suffixIcon: suffix,
            contentPadding: const EdgeInsets.symmetric(
              horizontal: MemoraSpacing.md,
              vertical: MemoraSpacing.md,
            ),
            enabledBorder: OutlineInputBorder(
              borderRadius: borderRadius,
              borderSide: BorderSide(
                color: hasError ? c.error : c.outline,
                width: 1.5,
              ),
            ),
            focusedBorder: OutlineInputBorder(
              borderRadius: borderRadius,
              borderSide: BorderSide(
                color: hasError ? c.error : c.primary,
                width: 2,
              ),
            ),
          ),
        ),
        if (hasError) ...[
          const SizedBox(height: MemoraSpacing.xs),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.only(top: 2),
                child: AppIcon(AppIconName.info, size: 18, color: c.error),
              ),
              const SizedBox(width: MemoraSpacing.xs),
              Expanded(
                child: Text(
                  errorText!,
                  style: context.textStyles.bodySmall?.copyWith(color: c.error),
                ),
              ),
            ],
          ),
        ] else if (helperText != null) ...[
          const SizedBox(height: MemoraSpacing.xs),
          Text(helperText!, style: context.textStyles.bodySmall),
        ],
      ],
    );
  }
}
