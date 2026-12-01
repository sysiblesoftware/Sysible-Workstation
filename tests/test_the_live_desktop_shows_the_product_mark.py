"""The live desktop's installer icon must be the Sysible product mark.

Reported from a live session with a screenshot: the "Install Sysible
Workstation" icon on the desktop was an S with a download arrow
(`sysible-install`), a glyph that appears nowhere else in the product -- not in
the dock, not on the lock screen, not on the website. It is the first thing
anyone sees of Sysible on a machine that is not yet Sysible, and it did not
look like Sysible.

`sysible-logo` is the product mark, generated from branding/logo/sysible-mark.svg
by branding/render-branding.py, and it is already what every other Sysible
launcher on the image asks for. These tests pin that, in both directions: the
OS installer names the mark, and no launcher goes back to the installer-specific
glyph.

Deliberately NOT asserted here: that `sysible-install.svg` is absent from the
tree. Nothing on the image wires it up any more -- the Calamares window and
sidebar icon is now the product mark too -- but the file is still a valid
themed icon in hicolor, and a test demanding its deletion would be about
tidiness rather than about anything a user can see.
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APPS = ROOT / "live-build/config/includes.chroot/usr/share/applications"
ICONS = ROOT / "live-build/config/includes.chroot/usr/share/icons/hicolor"

OS_INSTALLER = "install-sysible-workstation.desktop"
MARK = "sysible-logo"
RETIRED = "sysible-install"


def _entry(name):
    out = {}
    for line in (APPS / name).read_text().splitlines():
        if line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k] = v
    return out


def test_the_os_installer_launcher_wears_the_product_mark():
    icon = _entry(OS_INSTALLER).get("Icon", "")
    assert icon == MARK, (
        f"{OS_INSTALLER} has Icon={icon!r}; the live desktop's installer icon is "
        f"the first Sysible branding anyone sees, so it must be {MARK!r} -- the "
        "product mark -- not an installer-only glyph."
    )


@pytest.mark.parametrize("name", sorted(p.name for p in APPS.glob("*.desktop")))
def test_no_launcher_goes_back_to_the_download_arrow_glyph(name):
    icon = _entry(name).get("Icon", "")
    assert icon != RETIRED, (
        f"{name} is back on Icon={RETIRED!r}, the S-with-a-download-arrow. That "
        "glyph is for the Calamares window only; launchers wear the product mark."
    )


def test_the_mark_this_launcher_names_is_actually_shipped():
    """An Icon= naming something absent fails silently -- the desktop just draws
    a generic placeholder and nothing anywhere says why."""
    found = sorted(p.relative_to(ICONS).as_posix()
                   for p in ICONS.glob(f"*/apps/{MARK}.*"))
    assert found, f"no {MARK} icon is shipped under {ICONS}"
    assert any(p.endswith(".svg") for p in found), (
        f"{MARK} ships only rasters {found} -- the desktop scales the installer "
        "icon well past 96px, so a scalable form has to be there too."
    )
