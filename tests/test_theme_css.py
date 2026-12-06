"""Guards for phone compatibility (iPhone Safari / Samsung Internet) in ui/theme.css."""
import re

from ui import theme


def test_css_is_wrapped_and_free_of_user_placeholders() -> None:
    assert theme.CSS.startswith("<style>") and theme.CSS.endswith("</style>")
    assert "{{" not in theme.CSS and "%s" not in theme.CSS


def test_inputs_keep_16px_so_ios_does_not_zoom() -> None:
    assert re.search(r"textarea[^{]*\{[^}]*font-size:\s*16px", theme.CSS)


def test_safe_area_and_text_size_adjust_present() -> None:
    assert "env(safe-area-inset-bottom)" in theme.CSS
    assert "-webkit-text-size-adjust: 100%" in theme.CSS


def test_every_color_mix_declaration_has_a_fallback_before_it() -> None:
    css = re.sub(r"/\*.*?\*/", "", theme.CSS, flags=re.S)  # comments mention color-mix too
    for match in re.finditer(r"([^;{}]*color-mix\([^;]*;)", css):
        before = css[: match.start()]
        prop = match.group(1).strip().split(":")[0]
        # the declaration immediately before must set the same property (rgba fallback)
        last = [d for d in re.split(r"[;{]", before) if d.strip()][-1]
        assert last.strip().startswith(prop), f"no fallback for {prop}"


def test_signed_out_nav_covers_every_signed_in_path() -> None:
    from ui import nav
    paths = nav.url_paths()
    assert len(paths) == len(set(paths)) and "tasks" in paths
    names = {nav.login_stub(lambda: None, p).__name__ for p in paths}
    assert len(names) == len(paths)


def test_font_pairing_has_system_fallbacks_and_no_cliche_first_choice() -> None:
    assert re.search(r'--hh-font:\s*"Figtree",[^;]*sans-serif', theme.CSS)
    assert re.search(r'--hh-display:\s*"Fraunces",[^;]*serif', theme.CSS)
    assert "display=swap" in theme.CSS
    # @import is only valid before any rule, so it must precede every selector
    css = re.sub(r"/\*.*?\*/", "", theme.CSS.removeprefix("<style>"), flags=re.S).lstrip()
    assert css.startswith("@import")


def test_keyboard_focus_ring_and_reduced_motion_are_present() -> None:
    assert ":focus-visible" in theme.CSS and "outline: 3px solid" in theme.CSS
    assert re.search(r"prefers-reduced-motion:\s*reduce\)\s*\{[^@]*animation:\s*none", theme.CSS)


def _luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_palette_text_and_accent_meet_wcag_aa() -> None:
    pairs = [("#231f1a", "#f6f1e9"), ("#675f55", "#fffdf9"), ("#b4532a", "#fffdf9"),
             ("#ffffff", "#b4532a"), ("#8a5a00", "#fffdf9"), ("#c02a2a", "#fffdf9"),
             ("#f2ece3", "#16130f"), ("#b8ad9d", "#201c17"), ("#ee8d63", "#201c17"),
             ("#1d0f07", "#ee8d63"), ("#f2b84b", "#201c17"), ("#ff7b72", "#201c17")]
    for fg, bg in pairs:
        assert _contrast(fg, bg) >= 4.5, (fg, bg, _contrast(fg, bg))
        assert fg in theme.CSS or bg in theme.CSS  # the audited colours are the shipped ones


def _blend(fg: str, bg: str, alpha: float) -> str:
    f = [int(fg[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(bg[i:i + 2], 16) for i in (1, 3, 5)]
    mixed = (round(x * alpha + y * (1 - alpha)) for x, y in zip(f, b, strict=True))
    return "#" + "".join(f"{v:02x}" for v in mixed)


# token -> (light, dark), exactly as declared in polish.css
_TONES = {"nick": ("#3b5bdb", "#8ea2ff"), "natalie": ("#b81f55", "#ff8ab5"),
          "either": ("#5e6671", "#a9b0bb"), "ok": ("#26753a", "#5fd07a"),
          "warn": ("#8a5a00", "#f2b84b"), "bad": ("#c02a2a", "#ff7b72"),
          "accent": ("#8c3d1c", "#f6aa85")}
_SURFACE = ("#fffdf9", "#201c17")


def test_every_token_in_this_test_is_the_one_shipped_in_the_css() -> None:
    for light, dark in _TONES.values():
        assert light in theme.CSS and dark in theme.CSS


def test_badge_text_is_readable_on_its_own_tint_in_both_schemes() -> None:
    # .hh-badge paints text in the tone colour over a 14% tint of the same colour
    for scheme in (0, 1):
        for name, pair in _TONES.items():
            colour, surface = pair[scheme], _SURFACE[scheme]
            tint = _blend(colour, surface, 0.14)
            assert _contrast(colour, tint) >= 4.5, (name, scheme, _contrast(colour, tint))


def test_avatar_initials_and_selected_text_meet_aa() -> None:
    for scheme, on_av in ((0, "#ffffff"), (1, "#14110d")):
        for name in ("nick", "natalie", "either"):
            assert _contrast(on_av, _TONES[name][scheme]) >= 4.5, (name, scheme)
    # selected pill/tab text (--hh-accent-text) on the accent tint over the surface / page
    for text, accent, surface in (("#8c3d1c", "#b4532a", "#f6f1e9"),
                                  ("#f6aa85", "#ee8d63", "#201c17")):
        assert _contrast(text, _blend(accent, surface, 0.12)) >= 4.5


def test_button_gradient_ends_and_grocery_green_meet_aa() -> None:
    for text, ends in (("#ffffff", ("#b4532a", "#8c3d1c")),
                       ("#1d0f07", ("#ee8d63", "#c8643a")),
                       ("#ffffff", ("#178841", "#0f6a32")),
                       ("#05150b", ("#3ac26f", "#26a05a"))):
        for end in ends:
            assert _contrast(text, end) >= 4.5, (text, end, _contrast(text, end))
    assert _contrast("#0f6a32", "#fffdf9") >= 4.5 and _contrast("#7be3a3", "#201c17") >= 4.5


def test_section_heading_is_semantic_and_today_marker_is_whitelisted() -> None:
    import re as _re

    captured: list[str] = []
    original = theme.html_block
    theme.html_block = captured.append  # type: ignore[assignment]
    try:
        theme.section("Monday <b>1</b>", 2, "today")
        theme.section("Odd", None, "javascript:alert(1)")  # unknown tone must not reach the class
    finally:
        theme.html_block = original  # type: ignore[assignment]
    assert 'role="heading" aria-level="2"' in captured[0] and "hh-today" in captured[0]
    assert "<b>1</b>" not in captured[0] and "&lt;b&gt;" in captured[0]
    assert not _re.search(r'class="hh-section[^"]*javascript', captured[1])


def test_progress_ring_exposes_value_to_screen_readers() -> None:
    from ui import planner

    captured: list[str] = []
    original = theme.html_block
    theme.html_block = captured.append  # type: ignore[assignment]
    try:
        planner.hero("Hi", "Mon", 1, 4)
        planner.hero("Hi", "Mon", 0, 0)
    finally:
        theme.html_block = original  # type: ignore[assignment]
    assert 'role="progressbar"' in captured[0] and 'aria-valuenow="25"' in captured[0]
    assert 'aria-valuenow="100"' in captured[1]


def test_form_submit_buttons_and_tabs_use_the_selectors_this_streamlit_build_emits() -> None:
    # Streamlit emits stBaseButton-primaryFormSubmit for st.form_submit_button and a div[role=tab]
    # for tabs. Exact-match selectors silently missed both (white-on-light-orange in dark mode).
    polish = re.sub(r"/\*.*?\*/", "", theme.CSS.split("POLISH LAYER (r6)")[-1], flags=re.S)
    assert not re.search(r'\[data-testid="stBaseButton-primary"\]', polish)  # exact match only
    assert '[data-testid^="stBaseButton-primary"]' in polish
    assert 'button[role="tab"]' not in polish and '[role="tab"]' in polish


def test_loading_bar_and_reduced_motion_coexist() -> None:
    assert 'data-test-script-state="running"' in theme.CSS
    # the blanket reduced-motion block must come after the sweep so it can switch it off
    assert theme.CSS.rfind("hh-sweep 1.1s") < theme.CSS.rfind("prefers-reduced-motion: reduce")


def test_destructive_confirm_button_is_solid_and_readable() -> None:
    assert _contrast("#ffffff", "#c02a2a") >= 4.5   # light
    assert _contrast("#2a0a08", "#ff7b72") >= 4.5   # dark
    assert "--hh-danger: #c02a2a" in theme.CSS and "--hh-danger: #ff7b72" in theme.CSS
    assert 'st-key-del_"][class*="_yes"]' in theme.CSS


def test_display_font_rules_outrank_the_markdown_body_font_rule() -> None:
    # Regression: page titles rendered a Figtree <span> inside a Fraunces <h1>, because the
    # "markdown content = body font" rule out-ranked the heading rule. Both overrides must exist.
    md = '[data-testid="stMarkdownContainer"]'
    assert f"{md} :is(h1, h2, h3, h4) :is(span, div, a, b, strong, em, p)" in theme.CSS
    assert f"{md} :is(.hh-hi, .hh-brand, .hh-section, .hh-tile b" in theme.CSS
