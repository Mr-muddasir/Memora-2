import 'package:material_ui/material_ui.dart';

/// Design tokens for Memora (DESIGN.md §2, §4).
/// Never write raw hex colours in feature widgets; read via `context.colors`.
@immutable
class MemoraColors extends ThemeExtension<MemoraColors> {
  const new({
    required this.paper,
    required this.surface,
    required this.surfaceAlt,
    required this.ink,
    required this.inkSoft,
    required this.outline,
    required this.primary,
    required this.onPrimary,
    required this.primarySoft,
    required this.onPrimarySoft,
    required this.accentClay,
    required this.accentSun,
    required this.error,
    required this.doctor,
    required this.caretaker,
  });

  final Color paper;
  final Color surface;
  final Color surfaceAlt;
  final Color ink;
  final Color inkSoft;
  final Color outline;
  final Color primary;
  final Color onPrimary;
  final Color primarySoft;
  final Color onPrimarySoft;
  final Color accentClay;
  final Color accentSun;
  final Color error;
  final Color doctor;
  final Color caretaker;

  Color get patient => primary;

  /// Light palette tokens for warm-paper high-contrast UI.
  static const light = MemoraColors(
    paper: Color(0xFFFAF6EF),
    surface: Color(0xFFFFFDF8),
    surfaceAlt: Color(0xFFF0E9DC),
    ink: Color(0xFF1E2A28),
    inkSoft: Color(0xFF4A5754),
    outline: Color(0xFF8A7F6C),
    primary: Color(0xFF17594F),
    onPrimary: Color(0xFFFFFFFF),
    primarySoft: Color(0xFFD6EBE4),
    onPrimarySoft: Color(0xFF0B2F29),
    accentClay: Color(0xFFA8532F),
    accentSun: Color(0xFFE3A93B),
    error: Color(0xFFB3261E),
    doctor: Color(0xFF2F4F7F),
    caretaker: Color(0xFF566428),
  );

  /// Dark palette tokens for low-glare reading.
  static const dark = MemoraColors(
    paper: Color(0xFF121715),
    surface: Color(0xFF1A211F),
    surfaceAlt: Color(0xFF232C29),
    ink: Color(0xFFEAF0EC),
    inkSoft: Color(0xFFB7C4BE),
    outline: Color(0xFF6B7873),
    primary: Color(0xFF7FD1BF),
    onPrimary: Color(0xFF08241F),
    primarySoft: Color(0xFF1F3A35),
    onPrimarySoft: Color(0xFFD6EBE4),
    accentClay: Color(0xFFE09A78),
    accentSun: Color(0xFFE3B65A),
    error: Color(0xFFFFB4AB),
    doctor: Color(0xFF9DB8E3),
    caretaker: Color(0xFFB5C77A),
  );

  @override
  MemoraColors copyWith({
    Color? paper,
    Color? surface,
    Color? surfaceAlt,
    Color? ink,
    Color? inkSoft,
    Color? outline,
    Color? primary,
    Color? onPrimary,
    Color? primarySoft,
    Color? onPrimarySoft,
    Color? accentClay,
    Color? accentSun,
    Color? error,
    Color? doctor,
    Color? caretaker,
  }) {
    return MemoraColors(
      paper: paper ?? this.paper,
      surface: surface ?? this.surface,
      surfaceAlt: surfaceAlt ?? this.surfaceAlt,
      ink: ink ?? this.ink,
      inkSoft: inkSoft ?? this.inkSoft,
      outline: outline ?? this.outline,
      primary: primary ?? this.primary,
      onPrimary: onPrimary ?? this.onPrimary,
      primarySoft: primarySoft ?? this.primarySoft,
      onPrimarySoft: onPrimarySoft ?? this.onPrimarySoft,
      accentClay: accentClay ?? this.accentClay,
      accentSun: accentSun ?? this.accentSun,
      error: error ?? this.error,
      doctor: doctor ?? this.doctor,
      caretaker: caretaker ?? this.caretaker,
    );
  }

  @override
  MemoraColors lerp(ThemeExtension<MemoraColors>? other, double t) {
    if (other is! MemoraColors) return this;
    return MemoraColors(
      paper: Color.lerp(paper, other.paper, t)!,
      surface: Color.lerp(surface, other.surface, t)!,
      surfaceAlt: Color.lerp(surfaceAlt, other.surfaceAlt, t)!,
      ink: Color.lerp(ink, other.ink, t)!,
      inkSoft: Color.lerp(inkSoft, other.inkSoft, t)!,
      outline: Color.lerp(outline, other.outline, t)!,
      primary: Color.lerp(primary, other.primary, t)!,
      onPrimary: Color.lerp(onPrimary, other.onPrimary, t)!,
      primarySoft: Color.lerp(primarySoft, other.primarySoft, t)!,
      onPrimarySoft: Color.lerp(onPrimarySoft, other.onPrimarySoft, t)!,
      accentClay: Color.lerp(accentClay, other.accentClay, t)!,
      accentSun: Color.lerp(accentSun, other.accentSun, t)!,
      error: Color.lerp(error, other.error, t)!,
      doctor: Color.lerp(doctor, other.doctor, t)!,
      caretaker: Color.lerp(caretaker, other.caretaker, t)!,
    );
  }
}

/// 4-pt spacing scale (DESIGN.md §4).
abstract final class MemoraSpacing {
  static const double xxs = 4;
  static const double xs = 8;
  static const double sm = 12;
  static const double md = 16;
  static const double lg = 20;
  static const double xl = 24;
  static const double xxl = 32;
  static const double xxxl = 48;

  static const double minTouchTarget = 48;
  static const double primaryButtonHeight = 56;
  static const double maxParagraphWidth = 640;
}

/// Corner radii (DESIGN.md §4).
abstract final class MemoraRadii {
  static const double small = 12;
  static const double card = 20;
  static const double button = 28;
  static const double search = 30;
}

/// Motion durations and curves (DESIGN.md §4).
abstract final class MemoraMotion {
  static const Duration fast = Duration(milliseconds: 160);
  static const Duration normal = Duration(milliseconds: 220);
  static const Curve curve = Curves.easeOutCubic;

  /// Returns zero duration when the user has enabled reduced motion.
  static Duration of(BuildContext context, [Duration normalDuration = normal]) {
    return MediaQuery.disableAnimationsOf(context) ? Duration.zero : normalDuration;
  }
}

/// Convenience getters for accessing [MemoraColors] and [TextTheme] from a [BuildContext].
extension MemoraThemeContext on BuildContext {
  MemoraColors get colors => Theme.of(this).extension<MemoraColors>()!;
  TextTheme get textStyles => Theme.of(this).textTheme;
}
