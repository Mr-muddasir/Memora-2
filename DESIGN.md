# Memora — Design Specification (DESIGN.md)

**Companion to:** `Memora_PRD.md` (the PRD defines *what* the screens do; this file defines *how they look, feel and adapt*).
**Platform:** Android only (Flutter). Phones, foldables and tablets must all work.
**If this file and the PRD disagree:** the PRD wins on behaviour and safety; this file wins on visuals and layout.
**Assets:** all graphics are **SVG**. The ready-made files are in the `design_assets/` folder delivered with this document (34 icons, 9 illustrations, logo, Android adaptive icon, dark-theme generator).

---

## 1. Design idea: "the memory shelf"

Memora is about the small things people put down and later look for: keys, a photo, a note, a bell. The whole interface uses one calm idea: **a warm, well-kept shelf at home**, not a cold tech dashboard.

| Keep | Avoid |
|---|---|
| Warm paper background, deep pine green ink, one small clay/sun accent | Purple-to-blue gradients, glowing "AI" orbs, neon, glassmorphism, sparkle icons |
| Flat, honest shapes with a steady 2 dp outline | Stock 3D blobs, random abstract shapes, emoji as UI |
| Big readable words, one clear action per screen | Dense dashboards, tiny grey captions, many small icon buttons |
| Soft rounded corners, generous space, gentle shadows | Hard black borders, heavy drop shadows, pill-everything |
| Hand-made SVG illustrations in 3–4 theme colours | Photographic or raster illustrations |

**Personality words:** calm · warm · clear · trustworthy · unhurried. If a screen feels busy, remove things until it feels calm.

**How AI features look:** the AI is never a character. There is no robot, sparkle, chat bubble avatar or "magic" wording. AI results look like **normal, plain cards with a source underneath** and a small text label "Made by AI. Please check the source." (see PRD §21).

---

## 2. Colour

Colours are **design tokens**. Never write a hex value in a widget; always read a token from the theme. The contrast ratios below were computed (WCAG 2.x) and are a hard requirement; a unit test must recompute them (PRD §12.2).

### 2.1 Light theme

| Token | Hex | Use | Contrast shown |
|---|---|---|---|
| `paper` | `#FAF6EF` | App background | — |
| `surface` | `#FFFDF8` | Cards, sheets, text fields | — |
| `surfaceAlt` | `#F0E9DC` | Chips, grouped areas, skeleton base | — |
| `ink` | `#1E2A28` | Main text, icons | 13.8 : 1 on `paper` |
| `inkSoft` | `#4A5754` | Secondary text | 7.0 : 1 on `paper`, 6.3 : 1 on `surfaceAlt` |
| `outline` | `#8A7F6C` | Borders of inputs, dividers (non-text) | 3.7 : 1 on `paper` (≥ 3 : 1 for controls) |
| `primary` (pine) | `#17594F` | Primary buttons, links, active nav | 7.6 : 1 on `paper` |
| `onPrimary` | `#FFFFFF` | Text/icons on primary | 8.1 : 1 |
| `primarySoft` (mint) | `#D6EBE4` | Selected chips, info banners, icon wells | `#0B2F29` text on it 11.6 : 1 |
| `accentClay` | `#A8532F` | Small highlights only (bookmark, dot, illustration) | 4.9 : 1 on `paper`; white on clay 5.3 : 1 |
| `accentSun` | `#E3A93B` | Illustration highlight, unread dot | `ink` on sun 7.1 : 1 |
| `error` | `#B3261E` | **Errors only** | 6.1 : 1 on `paper` |
| `doctor` | `#2F4F7F` | Doctor role tint (header strip, avatar ring) | 7.7 : 1 |
| `caretaker` | `#566428` | Caretaker role tint | 6.0 : 1 |
| `patient` | = `primary` | Patient role tint | — |

### 2.2 Dark theme (follows system; warm dark, not pure black)

| Token | Hex | Contrast |
|---|---|---|
| `paper` | `#121715` | — |
| `surface` | `#1A211F` | — |
| `surfaceAlt` | `#232C29` | `#EAF0EC` text on it 12.4 : 1 |
| `ink` | `#EAF0EC` | 15.7 : 1 on `paper` |
| `inkSoft` | `#B7C4BE` | 10.1 : 1 on `paper`, 9.1 : 1 on `surface` |
| `outline` | `#6B7873` | 3.9 : 1 |
| `primary` | `#7FD1BF` | 10.2 : 1 on `paper` |
| `onPrimary` | `#08241F` | 9.2 : 1 on `primary` |
| `primarySoft` | `#1F3A35` | `#D6EBE4` text 9.8 : 1 |
| `accentClay` | `#E09A78` | 7.8 : 1 |
| `accentSun` | `#E3B65A` | — |
| `error` | `#FFB4AB` | 10.7 : 1 |
| `doctor` | `#9DB8E3` | 9.0 : 1 |
| `caretaker` | `#B5C77A` | 9.9 : 1 |

### 2.3 Colour rules
1. **No health colouring.** Blood pressure and blood sugar are shown in `ink`, always. Never red/amber/green, arrows, "high/low" icons or status tints on readings (PRD §3 rule 2).
2. **Accent colours never carry meaning.** Clay and sun are decoration and focus points only; they are not "warning" or "success" colours.
3. **Status chips** (Processing / Ready / Failed) use text + icon + `surfaceAlt` background. Only **Failed** may use the `error` colour for its text and icon.
4. Never use colour alone to show anything (PRD §12.2).
5. Elevation is shown with tone (`surface` on `paper`) and one soft shadow (`0 1 3 rgba(30,42,40,.10)`); no coloured shadows.

### 2.4 Token code (put in `core/theme/tokens.dart`)

```dart
@immutable
class MemoraColors extends ThemeExtension<MemoraColors> {
  const MemoraColors({
    required this.paper, required this.surface, required this.surfaceAlt,
    required this.ink, required this.inkSoft, required this.outline,
    required this.primary, required this.onPrimary, required this.primarySoft,
    required this.accentClay, required this.accentSun, required this.error,
    required this.doctor, required this.caretaker,
  });
  final Color paper, surface, surfaceAlt, ink, inkSoft, outline, primary, onPrimary,
      primarySoft, accentClay, accentSun, error, doctor, caretaker;

  static const light = MemoraColors(
    paper: Color(0xFFFAF6EF), surface: Color(0xFFFFFDF8), surfaceAlt: Color(0xFFF0E9DC),
    ink: Color(0xFF1E2A28), inkSoft: Color(0xFF4A5754), outline: Color(0xFF8A7F6C),
    primary: Color(0xFF17594F), onPrimary: Color(0xFFFFFFFF), primarySoft: Color(0xFFD6EBE4),
    accentClay: Color(0xFFA8532F), accentSun: Color(0xFFE3A93B), error: Color(0xFFB3261E),
    doctor: Color(0xFF2F4F7F), caretaker: Color(0xFF566428),
  );
  static const dark = MemoraColors(
    paper: Color(0xFF121715), surface: Color(0xFF1A211F), surfaceAlt: Color(0xFF232C29),
    ink: Color(0xFFEAF0EC), inkSoft: Color(0xFFB7C4BE), outline: Color(0xFF6B7873),
    primary: Color(0xFF7FD1BF), onPrimary: Color(0xFF08241F), primarySoft: Color(0xFF1F3A35),
    accentClay: Color(0xFFE09A78), accentSun: Color(0xFFE3B65A), error: Color(0xFFFFB4AB),
    doctor: Color(0xFF9DB8E3), caretaker: Color(0xFFB5C77A),
  );
  // copyWith / lerp implemented as usual (required by ThemeExtension).
}

extension MemoraTheme on BuildContext {
  MemoraColors get colors => Theme.of(this).extension<MemoraColors>()!;
}
```
Build the Material `ColorScheme` **from these tokens** (not `fromSeed`) so Material widgets and Memora widgets always agree.

---

## 3. Typography

| Item | Value |
|---|---|
| Font | **Atkinson Hyperlegible** (open licence, made for low vision). Bundle the TTF files in `assets/fonts/` (Regular 400, Bold 700). No runtime font download. |
| Fallback | Roboto |
| Scale (sp) | `display` 32/40 bold · `headline` 26/34 bold · `title` 21/28 bold · `body` **18/26** regular · `bodyStrong` 18/26 bold · `label` 16/22 bold · `caption` 14/20 regular (use rarely; never below 14) |
| Letter spacing | 0 (no tracking tricks) |
| Numbers | Use tabular figures for readings and times (`FontFeature.tabularFigures()`) so columns line up. Reading values use `headline` size. |
| Case | Sentence case everywhere. No ALL CAPS, no decorative fonts. |
| Scaling | Respect system font size up to **200 %**. Layouts must wrap or grow, never clip or ellipsize important text (names, answers, readings). Use `Flexible`/`Wrap`, not fixed heights for text containers. |
| Line length | Maximum about 65 characters per line for paragraphs (cap width, §5.4). |

---

## 4. Shape, spacing, elevation, motion

| Token | Value |
|---|---|
| Spacing scale (dp) | 4 · 8 · 12 · 16 · 20 · 24 · 32 · 48 |
| Screen side padding | 20 dp compact · 32 dp medium · 40 dp expanded |
| Vertical rhythm | 24 dp between sections, 12 dp between items in a list |
| Corner radius | 12 small (chips, inputs) · 20 cards · 28 buttons and sheets |
| Borders | 1.5 dp `outline` on inputs; cards have **no border**, only tone + soft shadow |
| Touch targets | ≥ 48 × 48 dp; primary buttons 56 dp high; spacing ≥ 8 dp between targets |
| Motion | 160–240 ms, `Curves.easeOutCubic`. Only fade, slide ≤ 24 dp and scale 0.97→1. No bounce, no parallax, no auto-playing loops. Respect `MediaQuery.disableAnimations` (use 0 ms). |
| Haptics | Light tap on successful save and on delete confirm only. |

---

## 5. Responsive layout

Memora must look intentional on a 320 dp-wide small phone, a large phone, a foldable and a 10-inch tablet, in portrait and landscape, at font scale 1.0 and 2.0.

### 5.1 Window size classes (use the **window width**, not the device name)

| Class | Width | Typical device | Navigation | Content layout |
|---|---|---|---|---|
| **Compact** | < 600 dp | Phones, portrait | Bottom navigation bar (3–5 items) | Single column, full width |
| **Medium** | 600–839 dp | Large phones landscape, small tablets, unfolded foldables | **Navigation rail** (left) | Single column with a centred max width, or two columns for list + detail |
| **Expanded** | ≥ 840 dp | Tablets, landscape tablets | **Navigation rail** with labels | Two panes: list on the left (360–420 dp), detail on the right |

```dart
enum WindowClass { compact, medium, expanded }

WindowClass windowClassOf(BuildContext c) {
  final w = MediaQuery.sizeOf(c).width;
  return w < 600 ? WindowClass.compact : (w < 840 ? WindowClass.medium : WindowClass.expanded);
}
```
Rules:
- Read size with `MediaQuery.sizeOf` / `LayoutBuilder`; never `Platform` checks or orientation locks. Do **not** lock orientation.
- Build **one** widget tree per screen that adapts (`AdaptiveScaffold`-style), not separate "tablet screens".
- Respect `SafeArea`, display cutouts, system gesture insets and the keyboard (`viewInsets`); forms scroll above the keyboard and the primary button stays reachable.
- Foldables: listen to `MediaQuery.displayFeatures`; never place important content across a hinge.

### 5.2 Adaptive components (build once in `core/layout/`)
`AdaptiveScaffold` (bar ↔ rail by class) · `TwoPane` (list + detail, collapses to a pushed route on compact) · `ContentWidth` (centres content and caps width) · `ResponsiveGrid` (1 column compact, 2 medium, 3 expanded, with `SliverGridDelegateWithMaxCrossAxisExtent`) · `AdaptiveSheet` (bottom sheet on compact, centred dialog 480 dp wide on medium/expanded).

### 5.3 Per-screen behaviour

| Screen | Compact | Medium | Expanded |
|---|---|---|---|
| Patient Home (S-05) | Search first, quick-add row, readings + reminders cards stacked, then memory list | Two columns of cards under the search; list below | Left pane: search + memory list. Right pane: selected memory detail or the Home cards when nothing is selected |
| Memory Detail (S-13) | Full screen route | Full screen with 640 dp max width | Right pane of Home |
| Photo / Item Answer (S-10, S-15) | Photo on top, details below | Photo left (45 %), details right | Same as medium, max width 1000 dp |
| Consultation Answer (S-16) | Answer, sources, notices stacked | Same, 720 dp max width | Answer left, sources right |
| Health Readings (S-17) | List | List + filter bar on one row | List left, report/filters right |
| Care Links / Reminders | List | List | List left, details right |
| Doctor Patient View (S-22) | Four sections as tabs | Four sections as tabs | Four sections side by side (2×2) |
| Forms (login, register, editors) | Full width | Centred 480 dp card on `paper` | Same as medium |
| Welcome / Login (S-01) | Illustration above form | Illustration left, form right | Same as medium, max width 960 dp |

### 5.4 Width limits
Text paragraphs and forms: max **640 dp**. Cards in a grid: min 280 dp, max 420 dp. Images keep aspect ratio (never stretched) and use `BoxFit.cover` inside rounded rectangles.

### 5.5 Required checks (golden + manual)
Test every key screen at: 320×640, 360×800, 412×915, 600×960 (small tablet), 840×1200, 1280×800 (landscape tablet), each at font scale 1.0 and 2.0, light and dark. No overflow errors, no clipped text, no unreachable buttons.

---

## 6. SVG policy: vectors instead of images

**Rule:** every icon, illustration, logo, empty state, splash and launcher graphic is an **SVG**. The only raster images in the app are the **user's own photographs** (and their server-made thumbnails).

### 6.1 Packages and pipeline
- `flutter_svg` to draw SVG, and `vector_graphics` + `vector_graphics_compiler` to **pre-compile** SVG at build time (faster start, smaller memory, no runtime XML parsing).
- Put the compile step in `pubspec.yaml` (Flutter ≥ 3.19):

```yaml
flutter:
  assets:
    - path: assets/icons/
      transformers:
        - package: vector_graphics_compiler
    - path: assets/illustrations/
      transformers:
        - package: vector_graphics_compiler
    - path: assets/illustrations_dark/
      transformers:
        - package: vector_graphics_compiler
    - path: assets/brand/
      transformers:
        - package: vector_graphics_compiler
```
- Folder layout copied from `design_assets/`: `assets/icons/*.svg`, `assets/illustrations/*.svg`, `assets/illustrations_dark/*.svg`, `assets/brand/*.svg`. Run `python tools/make_dark_svgs.py` after changing any illustration to regenerate the dark copies.

### 6.2 Icons
- 24 × 24 viewBox, **2 px stroke, round caps and joins, no fill**, drawn with `currentColor`. They colour themselves from the surrounding text colour.
- Always use the shared widget (never `SvgPicture` directly in features):

```dart
class AppIcon extends StatelessWidget {
  const AppIcon(this.name, {super.key, this.size = 24, this.color, this.semanticLabel});
  final String name; final double size; final Color? color; final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final c = color ?? IconTheme.of(context).color ?? context.colors.ink;
    return SvgPicture.asset(
      'assets/icons/$name.svg',
      width: size, height: size,
      theme: SvgTheme(currentColor: c),
      semanticsLabel: semanticLabel,
      excludeFromSemantics: semanticLabel == null,
    );
  }
}
```
- Sizes: 20 (inside chips), **24 (default)**, 28 (navigation), 32 (list leading wells), 48 (empty-state accents). Hit area is always ≥ 48 dp even if the icon is smaller (wrap in `AppIconButton`).
- Included icons (file name = icon name): `home search mic plus camera note voice transcript care_note readings bell links user calendar check trash edit back filter key pin share download pdf shield info close logout photo play stop wifi_off retry chevron`.
- To add an icon: same 24 grid, 2 px stroke, 2 px padding from the edge, no gradients, one `<g>` at most. Add the name to the `AppIcon` name enum so typos fail at compile time.
- **Icon meaning table** (use consistently): note = text note · voice = voice note · photo = photograph · transcript = consultation transcript · care_note = care note · readings = blood pressure/sugar · bell = reminders · links = care links · key = item / "where is it" · pin = place label.

### 6.3 Illustrations
- viewBox `0 0 240 180`, flat shapes, 2–4 theme colours, 3 px outline, a soft "floor" ellipse in `surfaceAlt`. No gradients, filters, blur, masks, embedded images or text inside the SVG (flutter_svg does not support them reliably, and text breaks translation).
- Pick the folder by brightness: `illustrations/` for light, `illustrations_dark/` for dark.

```dart
class Illustration extends StatelessWidget {
  const Illustration(this.name, {super.key, this.width = 220, this.label});
  final String name; final double width; final String? label;
  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    return SvgPicture.asset(
      'assets/${dark ? 'illustrations_dark' : 'illustrations'}/$name.svg',
      width: width, semanticsLabel: label, excludeFromSemantics: label == null,
    );
  }
}
```
- Width: 160 dp when the screen also has a list, 220 dp for full-screen empty states, 320 dp for the welcome screen on medium/expanded.
- Illustrations are decorative: `excludeFromSemantics` unless they carry meaning that the text next to them does not.

| File | Used on | Pair it with this text (PRD §21 / SRDS Table 3.31) |
|---|---|---|
| `welcome` | S-01 Login, S-02 Register (header) | App name + one-line purpose |
| `empty_memories` | S-05 when there are no memories | "Nothing saved yet. Add your first note, voice note or photo." |
| `item_not_found` | S-15 / search when no item stored | "No photo of this item has been saved." |
| `no_results` | S-14 | "No matching memories found." |
| `empty_readings` | S-17, S-24 | "No readings yet." (+ "Add reading" for Patient only) |
| `empty_reminders` | S-25 | "No reminders. Add one to get a notification." |
| `empty_links` | S-20, S-21, S-23 | "No linked people yet." |
| `offline` | Any screen, no internet | "No internet connection. Please connect and try again." |
| `error_generic` | Any screen, server error | "Something went wrong. Please try again." |
| `consent_ai` | First-use sheet of S-16 | External service notice (PRD §21) |

### 6.4 Brand and launcher
- `brand/memora_mark.svg` — app mark (pine tile, paper "M", one sun dot). Use at 32–96 dp in headers.
- `brand/memora_mark_mono.svg` — single colour version (`currentColor`) for the splash and notifications.
- Android launcher: **adaptive icon** from `brand/android_adaptive_foreground.svg` + `android_adaptive_background.svg` (108 dp canvas, content inside the 66 dp safe zone). Export to Android vector drawables (`res/drawable/ic_launcher_foreground.xml`) with Android Studio's SVG import or `vd-tool`, and reference them from `mipmap-anydpi-v26/ic_launcher.xml`. Add a monochrome layer for Android 13 themed icons.
- Splash (Android 12+ splash API): background `paper`, icon = vector drawable of the mark.
- Notification small icon: the mono mark as a white-only vector drawable (Android requirement).
- Do **not** ship PNG/JPG icons, sprite sheets or icon fonts.

### 6.5 SVG authoring rules (checklist for any new graphic)
1. Has `viewBox`; no fixed pixel sizes that fight the layout.
2. Only paths, rects, circles, ellipses, lines, polylines, groups. No `<image>`, `<filter>`, `<mask>`, `<foreignObject>`, `<style>` blocks, CSS variables or `<text>`.
3. Colours only from the token palette (§2). Icons use `currentColor`.
4. Simple: fewer than ~60 elements per illustration, fewer than ~6 per icon.
5. Run `svgo`-style cleanup (remove metadata, round to 1 decimal). Each file stays under 6 KB.
6. Has a `<title>` for illustrations.
7. Verified by a golden test at light and dark.

---

## 7. Components (visual spec)

Behaviour is in PRD §12.3. Visual details:

| Component | Spec |
|---|---|
| **AppButton primary** | Height 56, radius 28, `primary` fill, `onPrimary` label (`label` style), optional leading icon 24. Pressed: tone shift, no ripple colour flash. Disabled: 38 % opacity and no shadow. Full width on compact, intrinsic width (min 200) on medium/expanded. |
| **AppButton secondary** | Same size, `primarySoft` fill, `primary` label. |
| **AppButton text** | No fill, `primary` label, 48 dp tall. |
| **AppButton destructive** | `error` outline and label on `surface` (never a solid red block). Used only inside the confirm dialog and for "Delete account". |
| **AppTextField** | Label above the field (not floating), field 56 dp, `surface` fill, 1.5 dp `outline` border, 2 dp `primary` on focus, `error` border + message below with icon `info`. Helper text in `inkSoft`. |
| **SearchBarWithMic** | 60 dp tall, radius 30, `surface`, soft shadow, `search` icon left, hint "Ask anything, e.g. Where are my keys?", `mic` button 48 dp right inside a `primarySoft` circle. Always the first element of Patient Home. |
| **MemoryCard** | `surface`, radius 20, padding 16. Leading 40 dp rounded well in `primarySoft` with the type icon; title (`bodyStrong`, 2 lines max), preview (`body`, `inkSoft`, 2 lines), footer row: date/time (`caption`), author (for transcripts/care notes), status chip. Photos show a 72 dp rounded thumbnail on the right. |
| **StatusChip** | Height 28, radius 14, `surfaceAlt`, icon 16 + text `caption`. Failed: `error` text/icon and a "Retry" text button next to it. |
| **SourceCard** | Left 4 dp bar in `primary`, `surfaceAlt` fill, quoted passage (`body`), below: author · date (`caption`), "Open full record" text button. Always visible under an answer, never collapsed. |
| **AnswerCard** | `surface`, radius 20, padding 20, answer in `body`; directly under it the line "Made by AI. Please check the source." with `info` icon; the medical disclaimer below the sources in `caption`, `inkSoft`. |
| **NoticeBanner** | `primarySoft` fill, radius 16, icon `info` or `shield`, text `body`. Disclaimer variant uses `surfaceAlt`. |
| **ConfirmDialog** | `surface`, radius 28, max width 360, title, one sentence, two stacked-on-compact buttons: destructive "Delete" and text "Cancel". |
| **Bottom navigation** | 72 dp high, `surface`, active item = `primarySoft` pill behind the icon (56×32) + bold label; inactive `inkSoft`. Labels always visible. |
| **Navigation rail** | 88 dp wide (medium) / 104 dp with extended labels (expanded), same active pill, mark at the top, profile at the bottom. |
| **Add button** | Centre of the Patient bar on compact: 56 dp rounded-square (radius 20) `primary` button with `plus`; on rail: extended button "Add" at the top. |
| **List dividers** | None between cards; 12 dp gap. Inside a card use 1 dp `surfaceAlt` line. |
| **Skeletons** | `surfaceAlt` shapes with a slow 1.4 s opacity pulse 0.6 ↔ 1.0 (no shimmer sweep); off when animations are disabled. |
| **EmptyState** | Illustration (§6.3) centred, title (`title`), one sentence (`body`, `inkSoft`), one primary button if an action exists. Top padding 48. |
| **ErrorState** | Illustration `error_generic` or `offline`, plain message, `Retry` button. No codes. |
| **Role header strip** | 6 dp tall bar at the very top of Doctor and Caretaker screens in the role tint; Patient has none. Role name also appears as text in the profile (not colour alone). |

---

## 8. Key screens (layout intent)

All text comes from the SRDS (screen table S-01…S-29). Layouts below are for **compact**; §5.3 shows how they adapt.

**Welcome / Login (S-01):** `welcome` illustration (220 dp) → app name (`display`) → one line "Find your things. Remember what matters." → email field → password field (show/hide toggle) → primary "Log in" → text buttons "Create account", "Forgot password". The privacy notice link sits at the bottom.

**Patient Home (S-05):** top row: greeting ("Good morning, Anna" — name from profile) and profile avatar button. Then **SearchBarWithMic**. Then a horizontal row of four quick-add tiles (Note, Voice, Photo, Transcript) — 88 dp square tiles, icon 32 on `primarySoft`, label below. Then "Latest readings" card (two big numbers with plain units, date underneath, neutral colour) and "Next reminder" card. If link requests are pending, a `NoticeBanner` with a "Review" button appears above the cards. Then the filter chips (horizontally scrollable) and the memory list.

**Add Memory (S-06):** a bottom sheet (compact) or dialog (medium+) with four large rows: icon well, title, one-line help ("Voice note — speak, we write it down. English only.").

**Voice Recorder (S-08):** big timer (`display`, tabular), a 72 dp round record button (`primary`, `mic` icon; while recording it becomes `stop` and the ring pulses slowly), simple 5-bar level indicator drawn with a `CustomPainter`, notice "English only." under the timer, then "Discard" and "Save". After saving the transcript appears under the player in an editable field.

**Photo Details (S-10):** photo (rounded 20, full width), place row (`pin` icon + label + edit), time row, then "Items in this photo" as removable chips (`detected` = outlined chip with small camera icon, `entered by you` = filled chip with edit icon), "Add item" chip, the detected-items notice, status and Retry if Failed.

**Item Answer (S-15):** the latest photo large; under it the item name (`headline`) with `key` icon, place row, time row, then the fixed sentence in a `NoticeBanner` ("Last seen in a photo taken on … The item may have moved."). Below: "Earlier sightings" as small thumbnail cards.

**Consultation Answer (S-16):** question as a quiet quote at the top; **AnswerCard**; "Where this came from" header; **SourceCard**s; disclaimer. A progress bar (indeterminate, `primary`) with the text "Reading your records…" while waiting.

**Health Readings (S-17):** filter chips (type, date range) → list rows: date and time left, values right in `headline` with the unit in `body`; note below in `inkSoft`. No colours, no trend arrows. A neutral line chart is optional and, if drawn, uses `ink` at 2 dp and no threshold bands. The notice "Memora stores readings for reference. It does not interpret them." sits at the top.

**Care Links (S-20):** for a Patient, each request is a card with sender name, role badge (text + role tint dot), what they will see (bullet list), and "Accept" / "Decline" buttons side by side. Existing links show a row with "End link" as a text button.

**Doctor Patient View (S-22) / Care Summary (S-24):** header with patient name and role strip; tabs or sections as in the SRDS; "Add transcript" and "Add care note" as a floating extended button (Doctor).

**Reminders (S-25–S-27):** grouped list "Upcoming" / "Completed"; each row has a round check button (48 dp), title, time, category chip and creator name. Editor uses large date and time pickers with the Material 3 dial replaced by input mode when font scale > 1.3.

**Profile / About (S-28, S-29):** avatar (initials on role-tint circle), name, email, role; actions; About screen uses `shield` and `info` icons for privacy and disclaimer blocks.

---

## 9. Content and tone (microcopy)

- Plain words, short sentences, active voice, no jargon ("Sign in" is "Log in" as in the SRDS; never "authenticate", "sync", "token", "AI model").
- Say what happened and what to do next. No exclamation marks, no jokes, no blame ("You entered…").
- Buttons are verbs: Save, Cancel, Retry, Delete, Search, Accept, Decline, End link.
- Use the exact strings of PRD §21 and SRDS Table 3.31. All strings live in ARB files.
- Never say "smart", "magic", "intelligent assistant". When AI is involved, say "Made by AI. Please check the source."
- Dates: "Tue 8 Dec, 2:05 pm" (local time, 12-hour with am/pm); relative words ("today", "yesterday") only for the last two days.

---

## 10. Accessibility (design side)

- All contrast values in §2 are required. Test them in CI.
- Targets ≥ 48 dp; focus order follows reading order; every icon-only control has a `semanticLabel` ("Record voice", "Delete note").
- Support TalkBack and **Switch Access**; support keyboard focus rings (2 dp `primary` outline, 2 dp offset) for tablets with keyboards.
- Never convey meaning by colour alone; status always has text.
- Respect "remove animations", "bold text", "high contrast text" and "display size" system settings.
- Voice input is always an alternative to typing, never the only way.
- Illustrations are decorative and hidden from screen readers unless they carry meaning.

---

## 11. Quality gates for design

A screen is "design-complete" when:
1. Uses only tokens (no raw hex, no raw font sizes, no magic spacing numbers outside §4).
2. Uses `AppIcon` / `Illustration` for every graphic; no `Image.asset` for icons or illustrations; no `Icons.*` from Material.
3. Passes golden tests at the sizes in §5.5, light and dark, font scale 1.0 and 2.0.
4. Has loading (skeleton), empty (illustration + one action), error and offline states.
5. Passes the contrast test and a TalkBack smoke test.
6. Looks calm: at most **one** primary button visible, at most **three** text styles above the fold, no more than **two** accent colours on screen at once.
7. Release APK adds no raster graphics other than user photos and the launcher fallback required by Android.

---

## 12. Deliverables from the design side

- `design_assets/` copied into `mobile/assets/` (icons, illustrations, illustrations_dark, brand) and `tools/make_dark_svgs.py` kept in the repo.
- `core/theme/` (tokens, `ThemeData` light/dark, text theme), `core/layout/` (window class, adaptive scaffold, two-pane, content width), `core/widgets/` (components of §7), `core/graphics/` (`AppIcon`, `Illustration`).
- A **"Gallery" screen** (debug builds only) showing all colours, text styles, components, icons and illustrations in light and dark, so the design can be reviewed in one place.
- Golden images stored in `mobile/test/goldens/`.
