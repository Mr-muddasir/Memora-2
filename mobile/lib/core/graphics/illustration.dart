import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/theme/tokens.dart';

/// All 10 SVG illustrations from DESIGN.md §6.3.
enum IllustrationName {
  welcome('welcome'),
  emptyMemories('empty_memories'),
  itemNotFound('item_not_found'),
  noResults('no_results'),
  emptyReadings('empty_readings'),
  emptyReminders('empty_reminders'),
  emptyLinks('empty_links'),
  offline('offline'),
  errorGeneric('error_generic'),
  consentAi('consent_ai');

  new(this.fileName);
  final String fileName;
}

/// Renders a flat theme-aware SVG illustration (light or dark copy).
class Illustration extends StatelessWidget {
  const new(
    this.name, {
    super.key,
    this.width = 220,
    this.semanticLabel,
  });

  final IllustrationName name;
  final double width;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final folder = dark ? 'illustrations_dark' : 'illustrations';
    return SvgPicture.asset(
      'assets/$folder/${name.fileName}.svg',
      width: width,
      semanticsLabel: semanticLabel,
      excludeFromSemantics: semanticLabel == null,
    );
  }
}

/// Renders the Memora brand mark SVG (colour or monochrome).
class BrandMark extends StatelessWidget {
  const new({
    super.key,
    this.size = 48,
    this.monochrome = false,
    this.color,
  });

  final double size;
  final bool monochrome;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    if (monochrome) {
      final c = color ?? context.colors.primary;
      return SvgPicture.asset(
        'assets/brand/memora_mark_mono.svg',
        width: size,
        height: size,
        theme: SvgTheme(currentColor: c),
        excludeFromSemantics: true,
      );
    }
    return SvgPicture.asset(
      'assets/brand/memora_mark.svg',
      width: size,
      height: size,
      excludeFromSemantics: true,
    );
  }
}
