#!/usr/bin/env python3
"""Author all Memora SVG assets following DESIGN.md §6 exactly.

- 34 icons in `mobile/assets/icons/` (24x24, 2px stroke, round caps/joins, no fill, currentColor)
- 10 light illustrations in `mobile/assets/illustrations/` (240x180, 3px outline, token colours)
- 4 brand/launcher SVGs in `mobile/assets/brand/`
Then invoke `make_dark_svgs.py` to generate `mobile/assets/illustrations_dark/`.
"""

from __future__ import annotations

from pathlib import Path

from make_dark_svgs import main as make_dark_main

# --- Design tokens (light theme, DESIGN.md §2.1) ---
PAPER = "#FAF6EF"
SURFACE = "#FFFDF8"
SURFACE_ALT = "#F0E9DC"
INK = "#1E2A28"
INK_SOFT = "#4A5754"
OUTLINE = "#8A7F6C"
PRIMARY = "#17594F"
ON_PRIMARY = "#FFFFFF"
PRIMARY_SOFT = "#D6EBE4"
CLAY = "#A8532F"
SUN = "#E3A93B"
ERROR = "#B3261E"


def _icon_svg(body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">\n'
        f"  {body}\n"
        "</svg>\n"
    )


ICONS: dict[str, str] = {
    "home": '<path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9.5"/><path d="M9 21v-6h6v6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><line x1="20" y1="20" x2="16.2" y2="16.2"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><line x1="12" y1="18" x2="12" y2="21"/><line x1="9" y1="21" x2="15" y2="21"/>',
    "plus": '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
    "camera": '<path d="M4 8a2 2 0 0 1 2-2h2l1.5-2h5L16 6h2a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.5"/>',
    "note": '<rect x="4" y="3" width="16" height="18" rx="2"/><line x1="8" y1="8" x2="16" y2="8"/><line x1="8" y1="12" x2="16" y2="12"/><line x1="8" y1="16" x2="13" y2="16"/>',
    "voice": '<line x1="4" y1="10" x2="4" y2="14"/><line x1="8" y1="7" x2="8" y2="17"/><line x1="12" y1="4" x2="12" y2="20"/><line x1="16" y1="7" x2="16" y2="17"/><line x1="20" y1="10" x2="20" y2="14"/>',
    "transcript": '<path d="M6 3h9l5 5v13H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M15 3v5h5"/><line x1="8" y1="12" x2="16" y2="12"/><line x1="8" y1="16" x2="14" y2="16"/>',
    "care_note": '<rect x="4" y="4" width="16" height="16" rx="2"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/>',
    "readings": '<polyline points="3,12 7,12 10,6 14,18 17,12 21,12"/>',
    "bell": '<path d="M18 16H6l1.5-2.5V10a4.5 4.5 0 0 1 9 0v3.5L18 16Z"/><path d="M10 19a2 2 0 0 0 4 0"/>',
    "links": '<path d="M10 14a4 4 0 0 1 0-5.7l2.3-2.3a4 4 0 0 1 5.7 5.7l-1.2 1.2"/><path d="M14 10a4 4 0 0 1 0 5.7L11.7 18a4 4 0 0 1-5.7-5.7l1.2-1.2"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 20a8 8 0 0 1 16 0"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><line x1="8" y1="3" x2="8" y2="7"/><line x1="16" y1="3" x2="16" y2="7"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "check": '<polyline points="5,13 10,18 19,7"/>',
    "trash": '<polyline points="4,7 20,7"/><path d="M9 7V4h6v3"/><path d="M6 7l1 13a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-13"/>',
    "edit": '<path d="M4 20h4l11-11-4-4L4 16v4Z"/><line x1="13" y1="7" x2="17" y2="11"/>',
    "back": '<line x1="19" y1="12" x2="5" y2="12"/><polyline points="11,6 5,12 11,18"/>',
    "filter": '<path d="M4 5h16l-6 7v6l-4 2v-8L4 5Z"/>',
    "key": '<circle cx="8" cy="14" r="4"/><path d="M11 11l8-8"/><line x1="16" y1="6" x2="19" y2="9"/><line x1="14" y1="8" x2="16" y2="10"/>',
    "pin": '<path d="M12 21s-6-5.5-6-10.5a6 6 0 1 1 12 0C18 15.5 12 21 12 21Z"/><circle cx="12" cy="10.5" r="2"/>',
    "share": '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><line x1="8.3" y1="10.8" x2="15.7" y2="6.2"/><line x1="8.3" y1="13.2" x2="15.7" y2="17.8"/>',
    "download": '<line x1="12" y1="4" x2="12" y2="15"/><polyline points="7,10 12,15 17,10"/><path d="M4 19h16"/>',
    "pdf": '<path d="M6 3h8l5 5v13H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M14 3v5h5"/><rect x="8" y="13" width="8" height="4" rx="1"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.5 7.5-8 9-4.5-1.5-8-4.5-8-9V6l8-3Z"/><polyline points="9,12 11,14 15,10"/>',
    "info": '<circle cx="12" cy="12" r="9"/><line x1="12" y1="11" x2="12" y2="16"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
    "close": '<line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/>',
    "logout": '<path d="M9 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4"/><polyline points="15,8 20,12 15,16"/><line x1="20" y1="12" x2="9" y2="12"/>',
    "photo": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 16l-5-5-6 6-3-3-4 4"/>',
    "play": '<path d="M7 5l12 7-12 7V5Z"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "wifi_off": '<line x1="3" y1="3" x2="21" y2="21"/><path d="M5 10a11 11 0 0 1 4-2.5"/><path d="M14 7.5A11 11 0 0 1 19 10"/><path d="M8.5 13.5a6 6 0 0 1 3-1"/><circle cx="12" cy="18" r="1"/>',
    "retry": '<path d="M4 12a8 8 0 1 1 2.3 5.6"/><polyline points="4,17 4,12 9,12"/>',
    "chevron": '<polyline points="9,6 15,12 9,18"/>',
}


def _ill_svg(title: str, body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 180" fill="none">\n'
        f"  <title>{title}</title>\n"
        f'  <ellipse cx="120" cy="154" rx="92" ry="14" fill="{SURFACE_ALT}"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


ILLUSTRATIONS: dict[str, tuple[str, str]] = {
    "welcome": (
        "A warm home shelf with keys, a notebook, a framed photo and a small bell",
        f'  <rect x="32" y="132" width="176" height="14" rx="7" fill="{CLAY}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <rect x="46" y="78" width="44" height="54" rx="6" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <rect x="54" y="88" width="28" height="22" rx="3" fill="{PRIMARY_SOFT}" stroke="{INK}" stroke-width="2.5"/>\n'
        f'  <circle cx="64" cy="97" r="4" fill="{SUN}"/>\n'
        f'  <rect x="102" y="86" width="38" height="46" rx="5" fill="{PRIMARY}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <line x1="112" y1="100" x2="130" y2="100" stroke="{ON_PRIMARY}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="112" y1="110" x2="126" y2="110" stroke="{ON_PRIMARY}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <circle cx="164" cy="116" r="12" fill="{SUN}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <path d="M174 108l16-14" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="184" y1="99" x2="190" y2="105" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <circle cx="120" cy="48" r="18" fill="{PRIMARY_SOFT}" stroke="{PRIMARY}" stroke-width="3"/>\n'
        f'  <circle cx="120" cy="48" r="6" fill="{SUN}"/>',
    ),
    "empty_memories": (
        "An open tidy shelf ready for the first saved memory",
        f'  <rect x="38" y="124" width="164" height="14" rx="7" fill="{PRIMARY_SOFT}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <rect x="78" y="54" width="84" height="70" rx="10" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <line x1="96" y1="78" x2="144" y2="78" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="96" y1="92" x2="136" y2="92" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <circle cx="158" cy="54" r="16" fill="{PRIMARY}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <line x1="158" y1="47" x2="158" y2="61" stroke="{ON_PRIMARY}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="151" y1="54" x2="165" y2="54" stroke="{ON_PRIMARY}" stroke-width="3" stroke-linecap="round"/>',
    ),
    "item_not_found": (
        "A key silhouette next to a calm magnifying glass",
        f'  <rect x="52" y="58" width="94" height="72" rx="12" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <circle cx="86" cy="96" r="11" fill="{PRIMARY_SOFT}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <line x1="97" y1="96" x2="124" y2="96" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="114" y1="96" x2="114" y2="104" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <circle cx="158" cy="86" r="24" fill="{PRIMARY_SOFT}" stroke="{PRIMARY}" stroke-width="3"/>\n'
        f'  <line x1="175" y1="103" x2="192" y2="120" stroke="{PRIMARY}" stroke-width="5" stroke-linecap="round"/>\n'
        f'  <circle cx="158" cy="86" r="6" fill="{SUN}"/>',
    ),
    "no_results": (
        "A calm folder and magnifying glass with no matching pages",
        f'  <path d="M56 64h44l10 12h74v60a8 8 0 0 1-8 8H64a8 8 0 0 1-8-8V64Z" fill="{SURFACE}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>\n'
        f'  <circle cx="122" cy="104" r="18" fill="{PRIMARY_SOFT}" stroke="{PRIMARY}" stroke-width="3"/>\n'
        f'  <line x1="135" y1="117" x2="148" y2="130" stroke="{PRIMARY}" stroke-width="4" stroke-linecap="round"/>\n'
        f'  <line x1="114" y1="104" x2="130" y2="104" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>',
    ),
    "empty_readings": (
        "A clean notebook page ready for blood pressure and blood sugar readings",
        f'  <rect x="64" y="42" width="112" height="100" rx="12" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <rect x="80" y="60" width="80" height="22" rx="6" fill="{PRIMARY_SOFT}" stroke="{INK}" stroke-width="2.5"/>\n'
        f'  <polyline points="88,71 102,71 108,65 116,77 124,71 152,71" stroke="{PRIMARY}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>\n'
        f'  <line x1="84" y1="102" x2="156" y2="102" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="84" y1="118" x2="136" y2="118" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>',
    ),
    "empty_reminders": (
        "A calm bell resting above a neat schedule card",
        f'  <rect x="62" y="90" width="116" height="50" rx="10" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <line x1="82" y1="110" x2="158" y2="110" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="82" y1="124" x2="134" y2="124" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <path d="M142 82H98l6-10V58a16 16 0 0 1 32 0v14l6 10Z" fill="{SUN}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>\n'
        f'  <circle cx="120" cy="86" r="5" fill="{CLAY}" stroke="{INK}" stroke-width="2.5"/>',
    ),
    "empty_links": (
        "Two gentle circles representing a patient and a linked care partner",
        f'  <circle cx="84" cy="90" r="28" fill="{PRIMARY_SOFT}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <circle cx="156" cy="90" r="28" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <circle cx="84" cy="83" r="8" fill="{PRIMARY}"/>\n'
        f'  <path d="M70 105a14 14 0 0 1 28 0" stroke="{PRIMARY}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <circle cx="156" cy="83" r="8" fill="{CLAY}"/>\n'
        f'  <path d="M142 105a14 14 0 0 1 28 0" stroke="{CLAY}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="112" y1="90" x2="128" y2="90" stroke="{SUN}" stroke-width="4" stroke-linecap="round"/>',
    ),
    "offline": (
        "A calm cloud with a gentle diagonal bar indicating no connection",
        f'  <path d="M76 122h88a22 22 0 0 0 4-43.6A32 32 0 0 0 106 66a26 26 0 0 0-30 56Z" fill="{SURFACE}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>\n'
        f'  <line x1="84" y1="54" x2="156" y2="128" stroke="{CLAY}" stroke-width="4" stroke-linecap="round"/>\n'
        f'  <circle cx="120" cy="136" r="5" fill="{PRIMARY}"/>',
    ),
    "error_generic": (
        "A steady rounded card with a calm notice mark",
        f'  <rect x="64" y="48" width="112" height="90" rx="16" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <circle cx="120" cy="86" r="22" fill="{PRIMARY_SOFT}" stroke="{ERROR}" stroke-width="3"/>\n'
        f'  <line x1="120" y1="75" x2="120" y2="89" stroke="{ERROR}" stroke-width="3.5" stroke-linecap="round"/>\n'
        f'  <circle cx="120" cy="97" r="2.5" fill="{ERROR}"/>\n'
        f'  <line x1="92" y1="122" x2="148" y2="122" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>',
    ),
    "consent_ai": (
        "A shielded document showing records stay grounded and protected",
        f'  <rect x="54" y="54" width="84" height="86" rx="10" fill="{SURFACE}" stroke="{INK}" stroke-width="3"/>\n'
        f'  <line x1="72" y1="76" x2="120" y2="76" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="72" y1="92" x2="112" y2="92" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <line x1="72" y1="108" x2="104" y2="108" stroke="{OUTLINE}" stroke-width="3" stroke-linecap="round"/>\n'
        f'  <path d="M156 58l30 11v24c0 17-13 29-30 35-17-6-30-18-30-35V69l30-11Z" fill="{PRIMARY_SOFT}" stroke="{PRIMARY}" stroke-width="3" stroke-linejoin="round"/>\n'
        f'  <polyline points="144,93 153,102 169,85" stroke="{PRIMARY}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>',
    ),
}


BRAND: dict[str, str] = {
    "memora_mark.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">\n'
        "  <title>Memora mark</title>\n"
        f'  <rect x="4" y="4" width="56" height="56" rx="16" fill="{PRIMARY}"/>\n'
        f'  <path d="M18 46V20l14 15 14-15v26" stroke="{PAPER}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>\n'
        f'  <circle cx="48" cy="16" r="4" fill="{SUN}"/>\n'
        "</svg>\n"
    ),
    "memora_mark_mono.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">\n'
        "  <title>Memora monochrome mark</title>\n"
        '  <rect x="6" y="6" width="52" height="52" rx="14" stroke="currentColor" stroke-width="4"/>\n'
        '  <path d="M19 45V21l13 14 13-14v24" stroke="currentColor" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>\n'
        '  <circle cx="47" cy="17" r="3.5" fill="currentColor"/>\n'
        "</svg>\n"
    ),
    "android_adaptive_background.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 108" fill="none">\n'
        "  <title>Memora adaptive icon background</title>\n"
        f'  <rect width="108" height="108" fill="{PRIMARY}"/>\n'
        "</svg>\n"
    ),
    "android_adaptive_foreground.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 108" fill="none">\n'
        "  <title>Memora adaptive icon foreground</title>\n"
        f'  <path d="M34 72V38l20 21 20-21v34" stroke="{PAPER}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>\n'
        f'  <circle cx="76" cy="32" r="5" fill="{SUN}"/>\n'
        "</svg>\n"
    ),
}


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    assets = repo_root / "mobile" / "assets"
    icons_dir = assets / "icons"
    ill_dir = assets / "illustrations"
    brand_dir = assets / "brand"
    for d in (icons_dir, ill_dir, brand_dir):
        d.mkdir(parents=True, exist_ok=True)

    for name, body in ICONS.items():
        (icons_dir / f"{name}.svg").write_text(_icon_svg(body), encoding="utf-8", newline="\n")

    for name, (title, body) in ILLUSTRATIONS.items():
        (ill_dir / f"{name}.svg").write_text(_ill_svg(title, body), encoding="utf-8", newline="\n")

    for filename, content in BRAND.items():
        (brand_dir / filename).write_text(content, encoding="utf-8", newline="\n")

    print(f"Wrote {len(ICONS)} icons, {len(ILLUSTRATIONS)} illustrations, {len(BRAND)} brand SVGs")
    make_dark_main()


if __name__ == "__main__":
    main()
