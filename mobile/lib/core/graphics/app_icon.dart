import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/theme/tokens.dart';

/// All 34 SVG icon names from DESIGN.md §6.2.
/// Using an enum ensures icon typos fail at compile time.
enum AppIconName {
  home('home'),
  search('search'),
  mic('mic'),
  plus('plus'),
  camera('camera'),
  note('note'),
  voice('voice'),
  transcript('transcript'),
  careNote('care_note'),
  readings('readings'),
  bell('bell'),
  links('links'),
  user('user'),
  calendar('calendar'),
  check('check'),
  trash('trash'),
  edit('edit'),
  back('back'),
  filter('filter'),
  key('key'),
  pin('pin'),
  share('share'),
  download('download'),
  pdf('pdf'),
  shield('shield'),
  info('info'),
  close('close'),
  logout('logout'),
  photo('photo'),
  play('play'),
  stop('stop'),
  wifiOff('wifi_off'),
  retry('retry'),
  chevron('chevron');

  new(this.fileName);
  final String fileName;
}

/// Shared SVG icon widget (DESIGN.md §6.2).
/// Never call `SvgPicture` or `Icons.*` directly in feature code.
class AppIcon extends StatelessWidget {
  const new(
    this.name, {
    super.key,
    this.size = 24,
    this.color,
    this.semanticLabel,
  });

  final AppIconName name;
  final double size;
  final Color? color;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final c = color ?? IconTheme.of(context).color ?? context.colors.ink;
    return SvgPicture.asset(
      'assets/icons/${name.fileName}.svg',
      width: size,
      height: size,
      theme: SvgTheme(currentColor: c),
      semanticsLabel: semanticLabel,
      excludeFromSemantics: semanticLabel == null,
    );
  }
}
