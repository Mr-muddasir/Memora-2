import 'dart:math' as math;

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:memora/core/theme/tokens.dart';

/// Computes WCAG 2.x contrast ratio between two colours.
double contrastRatio(Color a, Color b) {
  final l1 = _relativeLuminance(a);
  final l2 = _relativeLuminance(b);
  final lighter = math.max(l1, l2);
  final darker = math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

double _relativeLuminance(Color c) {
  double channel(double v) =>
      v <= 0.03928 ? v / 12.92 : math.pow((v + 0.055) / 1.055, 2.4).toDouble();
  return 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b);
}

void main() {
  group('WCAG 2.x contrast ratios (DESIGN.md §2, PRD §12.2)', () {
    for (final (name, c) in [('light', MemoraColors.light), ('dark', MemoraColors.dark)]) {
      test('$name theme text pairs meet >= 4.5:1 and controls >= 3.0:1', () {
        // Primary body text pairs (aim >= 7:1)
        expect(contrastRatio(c.ink, c.paper), greaterThanOrEqualTo(7.0));
        expect(contrastRatio(c.ink, c.surface), greaterThanOrEqualTo(7.0));
        expect(contrastRatio(c.ink, c.surfaceAlt), greaterThanOrEqualTo(7.0));

        // Secondary text pairs (>= 4.5:1)
        expect(contrastRatio(c.inkSoft, c.paper), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.inkSoft, c.surface), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.inkSoft, c.surfaceAlt), greaterThanOrEqualTo(4.5));

        // Buttons & banners (>= 4.5:1)
        expect(contrastRatio(c.primary, c.paper), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.onPrimary, c.primary), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.onPrimarySoft, c.primarySoft), greaterThanOrEqualTo(4.5));

        // Error & role tints (>= 4.5:1)
        expect(contrastRatio(c.error, c.paper), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.error, c.surface), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.doctor, c.paper), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.caretaker, c.paper), greaterThanOrEqualTo(4.5));

        // Accent clay & non-text outline (>= 3.0:1 for controls)
        expect(contrastRatio(c.accentClay, c.paper), greaterThanOrEqualTo(4.5));
        expect(contrastRatio(c.outline, c.paper), greaterThanOrEqualTo(3.0));
      });
    }
  });
}
