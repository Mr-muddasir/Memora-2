import 'package:material_ui/material_ui.dart';
import 'package:memora/core/theme/tokens.dart';

/// Builds Material 3 light and dark themes directly from [MemoraColors]
/// so Material widgets and custom Memora widgets always agree (DESIGN.md §2.4, §3).
abstract final class AppTheme {
  /// Returns the Material 3 light theme using [MemoraColors.light].
  static ThemeData light() => _build(MemoraColors.light, Brightness.light);

  /// Returns the Material 3 dark theme using [MemoraColors.dark].
  static ThemeData dark() => _build(MemoraColors.dark, Brightness.dark);

  static ThemeData _build(MemoraColors c, Brightness brightness) {
    final scheme = ColorScheme(
      brightness: brightness,
      primary: c.primary,
      onPrimary: c.onPrimary,
      primaryContainer: c.primarySoft,
      onPrimaryContainer: c.onPrimarySoft,
      secondary: c.accentClay,
      onSecondary: c.onPrimary,
      secondaryContainer: c.surfaceAlt,
      onSecondaryContainer: c.ink,
      tertiary: c.accentSun,
      onTertiary: c.ink,
      error: c.error,
      onError: c.onPrimary,
      surface: c.surface,
      onSurface: c.ink,
      onSurfaceVariant: c.inkSoft,
      outline: c.outline,
      outlineVariant: c.surfaceAlt,
      surfaceContainerLowest: c.surface,
      surfaceContainerLow: c.paper,
      surfaceContainer: c.surface,
      surfaceContainerHigh: c.surfaceAlt,
      surfaceContainerHighest: c.surfaceAlt,
    );

    final textTheme = _textTheme(c);

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: scheme,
      scaffoldBackgroundColor: c.paper,
      textTheme: textTheme,
      extensions: [c],
      appBarTheme: AppBarTheme(
        backgroundColor: c.paper,
        foregroundColor: c.ink,
        elevation: 0,
        scrolledUnderElevation: 0,
        titleTextStyle: textTheme.titleLarge,
      ),
      cardTheme: CardThemeData(
        color: c.surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(MemoraRadii.card),
        ),
        margin: EdgeInsets.zero,
      ),
      dividerTheme: DividerThemeData(
        color: c.surfaceAlt,
        thickness: 1,
        space: 1,
      ),
      focusColor: c.primary.withValues(alpha: 0.14),
    );
  }

  static TextTheme _textTheme(MemoraColors c) {
    const family = 'Roboto';
    return TextTheme(
      displaySmall: TextStyle(
        fontFamily: family,
        fontSize: 32,
        height: 40 / 32,
        fontWeight: FontWeight.w700,
        letterSpacing: 0,
        color: c.ink,
      ),
      headlineMedium: TextStyle(
        fontFamily: family,
        fontSize: 26,
        height: 34 / 26,
        fontWeight: FontWeight.w700,
        letterSpacing: 0,
        color: c.ink,
      ),
      titleLarge: TextStyle(
        fontFamily: family,
        fontSize: 21,
        height: 28 / 21,
        fontWeight: FontWeight.w700,
        letterSpacing: 0,
        color: c.ink,
      ),
      bodyLarge: TextStyle(
        fontFamily: family,
        fontSize: 18,
        height: 26 / 18,
        fontWeight: FontWeight.w400,
        letterSpacing: 0,
        color: c.ink,
      ),
      bodyMedium: TextStyle(
        fontFamily: family,
        fontSize: 18,
        height: 26 / 18,
        fontWeight: FontWeight.w700,
        letterSpacing: 0,
        color: c.ink,
      ),
      labelLarge: TextStyle(
        fontFamily: family,
        fontSize: 16,
        height: 22 / 16,
        fontWeight: FontWeight.w700,
        letterSpacing: 0,
        color: c.ink,
      ),
      bodySmall: TextStyle(
        fontFamily: family,
        fontSize: 14,
        height: 20 / 14,
        fontWeight: FontWeight.w400,
        letterSpacing: 0,
        color: c.inkSoft,
      ),
    );
  }
}
