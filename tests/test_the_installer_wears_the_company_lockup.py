"""Company in the page, product on the bar — and each asset shaped for its slot.

The installer runs on a machine that is not Sysible yet, so both identities have
to appear. Getting there took three boots, and what each one taught is worth
keeping, because none of it is guessable from the config:

  1. The sidebar carried an S-with-a-download-arrow, a glyph used nowhere else
     in the product. Replaced with the SES company lockup.
  2. That looked wrong, and measuring the boot said why: Calamares' image slots
     do NOT preserve aspect. The 400x74 lockup (5.41:1) was forced into roughly
     72x54 (1.33:1) -- about a 4x horizontal squash. "SES" came out tall and
     narrow and the 2x27 accent rule came out 54px tall.
  3. Letterboxing the lockup to the slot's shape fixed the letterforms and made
     it a third of the slot tall, which was no better. A 6.4:1 mark has no good
     outcome in that slot.

So the two marks swapped places. The square product mark takes the sidebar,
where the stretch costs almost nothing, and the company lockup takes the welcome
hero -- measured at 189x190, the only slot with room for it.

Both assets are letterboxed to their slot's measured aspect. If a slot turns out
to preserve aspect after all, the padding is harmless; if it stretches like the
sidebar, the padding is what saves the artwork. Nothing here can run Calamares,
so safe-either-way is the only honest design.

And the ink follows the SURFACE, not the brand: the site serves #e9f0f7 on dark
and #131c30 on light. The lockup sits on the light grey hero, so it is navy.
Using the navy on the dark bar is what produced "why is SES blue".
"""
import re
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "live-build/config/includes.chroot/etc/calamares/branding/sysible"
DESC = BRAND / "branding.desc"
RENDERER = ROOT / "branding/render-branding.py"

LOCKUP = "ses-lockup.png"
SIDEBAR = "sidebar-mark.png"
HERO_ASPECT = 189 / 190          # measured on a boot of ISO #96
SIDEBAR_ASPECT = 72 / 54         # measured on the same boot, at 10x


def _images():
    out, inside = {}, False
    for line in DESC.read_text().splitlines():
        if re.match(r"^images:\s*$", line):
            inside = True
            continue
        if inside:
            if line and not line[0].isspace():
                break
            t = line.strip()
            if not t or t.startswith("#"):
                continue
            k, _, v = t.partition(":")
            out[k.strip()] = v.strip().strip('"')
    return out


def _png_size(path):
    d = path.read_bytes()[:24]
    assert d[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    return struct.unpack(">II", d[16:24])


def _ink_bbox(name):
    Image = pytest.importorskip("PIL.Image")
    img = Image.open(BRAND / name).convert("RGBA")
    bb = img.getbbox()
    assert bb, f"{name} is entirely transparent"
    return img, bb


# --- which mark is in which slot --------------------------------------------

def test_the_hero_carries_the_company_lockup():
    assert _images().get("productWelcome") == LOCKUP, (
        "productWelcome is the welcome-page hero, the only slot wide enough for a "
        f"6.4:1 lockup. Got {_images().get('productWelcome')!r}."
    )


def test_the_sidebar_carries_the_product_mark():
    assert _images().get("productLogo") == SIDEBAR, (
        "productLogo is the sidebar, which squashes its image to about 1.33:1. It "
        f"carries the square product mark. Got {_images().get('productLogo')!r}."
    )


def test_the_window_icon_stays_square():
    """productIcon is the window and taskbar icon; desktops draw it in a square."""
    w, h = _png_size(BRAND / _images()["productIcon"])
    assert 0.95 <= w / h <= 1.05, f"productIcon is {w}x{h}, which is not square"


@pytest.mark.parametrize("slot", ["productLogo", "productIcon", "productWelcome"])
def test_every_named_image_is_shipped(slot):
    p = BRAND / _images()[slot]
    assert p.exists(), f"branding.desc names {slot}={p.name} and it is not in the tree"


# --- each asset is shaped for the slot it goes in ---------------------------

@pytest.mark.parametrize("name,aspect,slot", [
    (LOCKUP, HERO_ASPECT, "hero"),
    (SIDEBAR, SIDEBAR_ASPECT, "sidebar"),
])
def test_the_canvas_matches_its_slot_so_the_slot_cannot_distort_it(name, aspect, slot):
    w, h = _png_size(BRAND / name)
    assert abs((w / h) - aspect) < 0.03, (
        f"{name} is {w}x{h} ({w / h:.3f}:1) but the {slot} slot is {aspect:.3f}:1. "
        f"Calamares will stretch it by {aspect / (w / h):.2f}x horizontally and the "
        "artwork will be distorted, as it was on ISO #96."
    )


def test_the_ink_inside_the_lockup_is_still_the_wide_company_mark():
    """The canvas is near-square by necessity; the MARK on it must not be. This
    catches the letterbox being refilled with a square product mark, which would
    satisfy the aspect check while quietly replacing the company logo."""
    img, bb = _ink_bbox(LOCKUP)
    iw, ih = bb[2] - bb[0], bb[3] - bb[1]
    assert iw / ih > 3.0, (
        f"the ink inside {LOCKUP} is {iw}x{ih} ({iw / ih:.2f}:1); the SES lockup is "
        "a wide 206x32 design, so anything near square is not it."
    )


@pytest.mark.parametrize("name", [LOCKUP, SIDEBAR])
def test_the_artwork_is_letterboxed_not_flush_to_the_canvas(name):
    """The padding is the whole mechanism: it is what the slot's stretch lands on
    instead of the artwork. Ink touching an edge means the canvas was fitted to
    the mark rather than to the slot."""
    img, bb = _ink_bbox(name)
    gaps = (bb[0], bb[1], img.width - bb[2], img.height - bb[3])
    assert min(gaps) >= 1, f"{name} ink touches a canvas edge (gaps l/t/r/b = {gaps})"
    assert max(gaps[1], gaps[3]) > img.height * 0.05, (
        f"{name} has almost no vertical padding (gaps {gaps}); there is nothing for "
        "the slot's stretch to consume."
    )


# --- the ink follows the surface --------------------------------------------

def test_the_lockup_is_dark_ink_for_the_light_hero():
    """The welcome page is light grey. The site's DARK-theme ink (#e9f0f7) is
    all but invisible on it -- which is exactly what the first swap shipped."""
    img, _ = _ink_bbox(LOCKUP)
    raw = img.tobytes()
    px = [tuple(raw[i:i + 4]) for i in range(0, len(raw), 4) if raw[i + 3] > 200]
    assert px, f"{LOCKUP} has no opaque pixels"
    mean = sum(sum(p[:3]) / 3 for p in px) / len(px)
    assert mean < 140, (
        f"{LOCKUP}'s mean ink is {mean:.0f}/255 -- too light to read on the light "
        "grey hero. It must be the site's LIGHT-theme ink (#131c30 / #53627e)."
    )


# --- provenance --------------------------------------------------------------

def test_no_branding_slot_goes_back_to_the_download_arrow_art():
    src = RENDERER.read_text()
    m = re.search(r'A\[C\("etc/calamares/branding/sysible/install-logo\.png"\)\]\s*=\s*(.+)', src)
    assert m, "render-branding.py no longer generates install-logo.png"
    assert "INSTALL_SVG" not in m.group(1), (
        "install-logo.png is rendered from INSTALL_SVG again -- that is the S with "
        "a download arrow, the glyph this change removed from the installer."
    )


def test_both_assets_are_generated_and_pinned():
    """A hand-dropped PNG drifts from the brand silently; every other branded
    asset here is generated and sha256-pinned in BRANDING.manifest."""
    src = RENDERER.read_text()
    for name, fn in ((LOCKUP, "def ses_lockup("), (SIDEBAR, "def letterboxed_mark(")):
        assert f"etc/calamares/branding/sysible/{name}" in src, \
            f"{name} is not generated by render-branding.py"
        assert fn in src, f"render-branding.py has no {fn.split('(')[0].split()[-1]}()"
    manifest = (ROOT / "branding/logo/BRANDING.manifest").read_text()
    for name in (LOCKUP, SIDEBAR):
        assert name in manifest, f"{name} is not pinned in BRANDING.manifest"
