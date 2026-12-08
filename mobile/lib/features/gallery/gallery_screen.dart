import 'package:material_ui/material_ui.dart';
import 'package:memora/core/graphics/app_icon.dart';
import 'package:memora/core/graphics/illustration.dart';
import 'package:memora/core/layout/window_class.dart';
import 'package:memora/core/theme/app_theme.dart';
import 'package:memora/core/theme/tokens.dart';
import 'package:memora/core/widgets/app_button.dart';
import 'package:memora/core/widgets/app_text_field.dart';
import 'package:memora/core/widgets/notice_banner.dart';
import 'package:memora/core/widgets/status_chip.dart';

/// Debug-only Design Gallery showing every token, text style, shared component,
/// all 34 SVG icons, all 10 SVG illustrations, and brand marks in light & dark
/// (DESIGN.md §12).
class GalleryScreen extends StatefulWidget {
  const new({super.key});

  @override
  State<GalleryScreen> createState() => _GalleryScreenState();
}

class _GalleryScreenState extends State<GalleryScreen> {
  bool _darkPreview = false;

  @override
  Widget build(BuildContext context) {
    final previewTheme = _darkPreview ? AppTheme.dark() : AppTheme.light();
    return Theme(
      data: previewTheme,
      child: Builder(
        builder: (ctx) {
          final c = ctx.colors;
          final pad = horizontalPaddingFor(windowClassOf(ctx));
          return Scaffold(
            backgroundColor: c.paper,
            appBar: AppBar(
              title: const Text('Design Gallery'),
              actions: [
                AppButton(
                  label: _darkPreview ? 'Light' : 'Dark',
                  variant: AppButtonVariant.text,
                  onPressed: () => setState(() => _darkPreview = !_darkPreview),
                ),
              ],
            ),
            body: ListView(
              padding: EdgeInsets.all(pad),
              children: [
                ContentWidth(
                  maxWidth: 960,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _section(ctx, 'Brand'),
                      const Wrap(
                        spacing: MemoraSpacing.xl,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          BrandMark(size: 64),
                          BrandMark(size: 64, monochrome: true),
                        ],
                      ),
                      _section(ctx, 'Colours'),
                      _ColorSwatches(colors: c),
                      _section(ctx, 'Typography'),
                      Text('Display 32 bold', style: ctx.textStyles.displaySmall),
                      Text('Headline 26 bold', style: ctx.textStyles.headlineMedium),
                      Text('Title 21 bold', style: ctx.textStyles.titleLarge),
                      Text('Body 18 regular — clear and unhurried.', style: ctx.textStyles.bodyLarge),
                      Text('Body strong 18 bold', style: ctx.textStyles.bodyMedium),
                      Text('Label 16 bold', style: ctx.textStyles.labelLarge),
                      Text('Caption 14 regular', style: ctx.textStyles.bodySmall),
                      _section(ctx, 'Components'),
                      Wrap(
                        spacing: MemoraSpacing.sm,
                        runSpacing: MemoraSpacing.sm,
                        children: [
                          AppButton(label: 'Save', icon: AppIconName.check, onPressed: () {}),
                          AppButton(
                            label: 'Cancel',
                            variant: AppButtonVariant.secondary,
                            onPressed: () {},
                          ),
                          AppButton(
                            label: 'Retry',
                            variant: AppButtonVariant.text,
                            onPressed: () {},
                          ),
                          AppButton(
                            label: 'Delete',
                            variant: AppButtonVariant.destructive,
                            onPressed: () {},
                          ),
                        ],
                      ),
                      const SizedBox(height: MemoraSpacing.md),
                      const AppTextField(
                        label: 'Email address',
                        hintText: 'anna@example.com',
                        helperText: 'We will send a verification link.',
                      ),
                      const SizedBox(height: MemoraSpacing.md),
                      const NoticeBanner(
                        text: 'This answer was created by an AI component. Please check the source text.',
                      ),
                      const SizedBox(height: MemoraSpacing.sm),
                      const NoticeBanner(
                        variant: NoticeBannerVariant.disclaimer,
                        icon: AppIconName.shield,
                        text: 'Memora stores readings for reference. It does not interpret them.',
                      ),
                      const SizedBox(height: MemoraSpacing.md),
                      Wrap(
                        spacing: MemoraSpacing.sm,
                        runSpacing: MemoraSpacing.sm,
                        children: [
                          const StatusChip(status: MemoryProcessingStatus.processing),
                          const StatusChip(status: MemoryProcessingStatus.ready),
                          StatusChip(status: MemoryProcessingStatus.failed, onRetry: () {}),
                        ],
                      ),
                      _section(ctx, 'Icons (${AppIconName.values.length})'),
                      Wrap(
                        spacing: MemoraSpacing.sm,
                        runSpacing: MemoraSpacing.sm,
                        children: [
                          for (final icon in AppIconName.values)
                            Container(
                              width: 88,
                              padding: const EdgeInsets.all(MemoraSpacing.sm),
                              decoration: BoxDecoration(
                                color: c.surface,
                                borderRadius: BorderRadius.circular(MemoraRadii.small),
                              ),
                              child: Column(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  AppIcon(icon, size: 28, color: c.ink),
                                  const SizedBox(height: MemoraSpacing.xxs),
                                  Text(
                                    icon.fileName,
                                    style: ctx.textStyles.bodySmall,
                                    textAlign: TextAlign.center,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ],
                              ),
                            ),
                        ],
                      ),
                      _section(ctx, 'Illustrations (${IllustrationName.values.length})'),
                      Wrap(
                        spacing: MemoraSpacing.md,
                        runSpacing: MemoraSpacing.md,
                        children: [
                          for (final ill in IllustrationName.values)
                            Container(
                              width: 240,
                              padding: const EdgeInsets.all(MemoraSpacing.md),
                              decoration: BoxDecoration(
                                color: c.surface,
                                borderRadius: BorderRadius.circular(MemoraRadii.card),
                              ),
                              child: Column(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Illustration(ill, width: 200),
                                  const SizedBox(height: MemoraSpacing.xs),
                                  Text(ill.fileName, style: ctx.textStyles.labelLarge),
                                ],
                              ),
                            ),
                        ],
                      ),
                      const SizedBox(height: MemoraSpacing.xxxl),
                    ],
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _section(BuildContext context, String title) {
    return Padding(
      padding: const EdgeInsets.only(top: MemoraSpacing.xl, bottom: MemoraSpacing.sm),
      child: Text(title, style: context.textStyles.titleLarge),
    );
  }
}

class _ColorSwatches extends StatelessWidget {
  const new({required this.colors});
  final MemoraColors colors;

  @override
  Widget build(BuildContext context) {
    final entries = <(String, Color)>[
      ('paper', colors.paper),
      ('surface', colors.surface),
      ('surfaceAlt', colors.surfaceAlt),
      ('ink', colors.ink),
      ('inkSoft', colors.inkSoft),
      ('outline', colors.outline),
      ('primary', colors.primary),
      ('primarySoft', colors.primarySoft),
      ('accentClay', colors.accentClay),
      ('accentSun', colors.accentSun),
      ('error', colors.error),
      ('doctor', colors.doctor),
      ('caretaker', colors.caretaker),
    ];

    return Wrap(
      spacing: MemoraSpacing.sm,
      runSpacing: MemoraSpacing.sm,
      children: [
        for (final (name, color) in entries)
          SizedBox(
            width: 96,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  height: 44,
                  decoration: BoxDecoration(
                    color: color,
                    borderRadius: BorderRadius.circular(MemoraRadii.small),
                    border: Border.all(color: colors.outline),
                  ),
                ),
                const SizedBox(height: MemoraSpacing.xxs),
                Text(name, style: context.textStyles.bodySmall),
              ],
            ),
          ),
      ],
    );
  }
}
