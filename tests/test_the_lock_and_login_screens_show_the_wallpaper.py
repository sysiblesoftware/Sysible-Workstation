"""The lock screen and the greeter must look like the wallpaper, not like a void.

"the workstation lock page doesn't mirror the currently selected wallpaper.
Make that happen."

It already mirrored it. gnome-shell 43 builds the unlock dialog's background with
a BackgroundManager given no settingsSchema, so it falls back to
org.gnome.desktop.background -- the desktop wallpaper, the right image already.
It then blurs it at sigma 60 and dims it to 0.55 (js/ui/unlockDialog.js).

A 60-pixel blur erases line art, and line art is what these wallpapers are.
Applying the shell's real treatment to the shipped files:

    dark styles    mean luminance  7-15 / 255   detail spread 1.5-2.6
    light styles   mean luminance 123-128       detail spread ~2.5  (flat grey)
    unblurred                     13.8          detail spread 11.7

At sigma 60 NO style is recognisable -- the dark ones go black and the light ones
go featureless. Raising brightness alone to 1.0 leaves the spread at 2.6: a
lighter flat field. The blur is what destroys the linework, so the blur is what
comes down.

The greeter is a different mechanism and had a different fault. It is painted
from #lockDialogGroup in gnome-shell-theme.gresource, which brand-greeter
rebuilds with sysible-login.png baked in. That PNG was a separate, sparser piece
of art -- same family as the wallpaper, visibly not the same image -- so the
login screen and the desktop did not match. It is now generated from the desktop
default wallpaper, and the test below is what stops the two drifting apart again.
"""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")
from PIL import Image, ImageEnhance, ImageFilter  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[1]
PKG = REPO / "packages/sysible-desktop-gnome"
UUID = "sysible-lockscreen@sysible.com"
EXT = PKG / "gnome-shell/extensions" / UUID
EXTENSIONS_DCONF = PKG / "dconf/05-sysible-extensions"
DESKTOP_DCONF = REPO / "live-build/config/includes.chroot/etc/dconf/db/local.d/00-sysible-desktop"
GREETER_PNG = REPO / "live-build/config/includes.chroot/usr/share/backgrounds/sysible/sysible-login.png"
ART = REPO / "packages/sysible-artwork/backgrounds"

SHELL_SIGMA, SHELL_BRIGHT = 60, 0.55          # gnome-shell's own values


# ---------------------------------------------------------------- packaging --
def test_the_extension_is_shipped_by_the_package():
    """It has to live in the package, not just includes.chroot: that is what lets
    `apt upgrade` deliver it to machines installed from an older image."""
    assert (EXT / "metadata.json").is_file()
    assert (EXT / "extension.js").is_file()
    installed = (PKG / "debian/install").read_text()
    assert f"gnome-shell/extensions/{UUID} usr/share/gnome-shell/extensions" in installed, \
        "the extension directory is not in debian/install, so the .deb will not carry it"


def test_the_extension_is_enabled_by_default():
    assert UUID in EXTENSIONS_DCONF.read_text(), \
        "shipped but not enabled — it would never load"


def test_the_metadata_covers_the_shell_this_image_ships():
    meta = json.loads((EXT / "metadata.json").read_text())
    assert meta["uuid"] == UUID, "a uuid that disagrees with the directory name never loads"
    assert "43" in meta["shell-version"], \
        "bookworm ships GNOME Shell 43; an extension that does not claim it is refused"


def test_enabling_it_cannot_outrun_what_the_build_verifies():
    """9500-sysible-verify walks enabled-extensions and fails the build when a
    uuid has no directory installed. A Workstation ISO already died on exactly
    that class of mismatch, so the two are checked against each other here, where
    it costs a second instead of 21 minutes."""
    enabled = re.search(r"^enabled-extensions=(.*)$", EXTENSIONS_DCONF.read_text(), re.M)
    assert enabled, "no enabled-extensions line at all"
    uuids = [u.strip(" '\"") for u in enabled.group(1).strip("[]").split(",")]
    ours = [u for u in uuids if u.startswith("sysible-")]
    for u in ours:
        assert (PKG / "gnome-shell/extensions" / u).is_dir(), (
            f"{u} is enabled but this package ships no such extension — "
            "9500 will fail the build")


# ------------------------------------------------- the extension's behaviour --
NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="no node to execute the extension with")
def _run_js(body, tmp_path):
    harness = tmp_path / "h.js"
    harness.write_text(
        """
        'use strict';
        const fs = require('fs');
        // A stand-in for the pieces of GNOME the extension touches.
        let scale = 2;
        globalThis.global = { stage: {} };
        function makeShell(withMethod) {
            const proto = {};
            if (withMethod)
                proto._updateBackgroundEffects = function () { this.calledOriginal = true; };
            return { UnlockDialog: { prototype: proto } };
        }
        globalThis.__mk = makeShell;
        globalThis.__load = function (shell) {
            globalThis.imports = {
                gi: { St: { ThemeContext: { get_for_stage: () => ({ scale_factor: scale }) } } },
                ui: { unlockDialog: shell },
            };
            const src = fs.readFileSync(%r, 'utf8');
            const mod = {};
            new Function('module', 'exports', src + '\\nmodule.exports={init,enable,disable};')(mod, {});
            return mod.exports;
        };
        %s
        """ % (str(EXT / "extension.js"), body))
    r = subprocess.run([NODE, str(harness)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


@pytest.mark.skipif(not NODE, reason="no node to execute the extension with")
def test_it_lowers_the_blur_and_scales_it_like_the_shell_does(tmp_path):
    out = _run_js(
        """
        const shell = __mk(true);
        const ext = __load(shell);
        ext.enable();
        let got = null;
        const dialog = {
            _backgroundGroup: [{ get_effect: n => n === 'blur' ? { set: o => { got = o; } } : null }],
        };
        shell.UnlockDialog.prototype._updateBackgroundEffects.call(dialog);
        console.log(JSON.stringify(got));
        """, tmp_path)
    got = json.loads(out)
    assert got["sigma"] < SHELL_SIGMA, "the blur was not reduced, so nothing changes"
    assert got["sigma"] == 10 * 2, \
        "sigma must be multiplied by the UI scale factor, as the shell does (stubbed at 2)"
    assert got["brightness"] > SHELL_BRIGHT


@pytest.mark.skipif(not NODE, reason="no node to execute the extension with")
def test_disabling_it_puts_the_shell_back_exactly(tmp_path):
    """An extension that does not restore leaves the shell permanently altered,
    including for the next login, where nothing would explain it."""
    out = _run_js(
        """
        const shell = __mk(true);
        const original = shell.UnlockDialog.prototype._updateBackgroundEffects;
        const ext = __load(shell);
        ext.enable();
        const patched = shell.UnlockDialog.prototype._updateBackgroundEffects !== original;
        ext.disable();
        const restored = shell.UnlockDialog.prototype._updateBackgroundEffects === original;
        console.log(JSON.stringify({ patched, restored }));
        """, tmp_path)
    r = json.loads(out)
    assert r["patched"], "enable() did not take effect"
    assert r["restored"], "disable() did not restore the shell's own method"


@pytest.mark.skipif(not NODE, reason="no node to execute the extension with")
def test_a_shell_without_that_method_is_left_alone(tmp_path):
    """If a GNOME upgrade renames or drops _updateBackgroundEffects, doing nothing
    is correct. Installing an override anyway would have disable() restore
    `undefined` over whatever the shell does use."""
    out = _run_js(
        """
        const shell = __mk(false);
        const ext = __load(shell);
        ext.enable();
        ext.disable();
        console.log(JSON.stringify({
            still_absent: !('_updateBackgroundEffects' in shell.UnlockDialog.prototype),
        }));
        """, tmp_path)
    assert json.loads(out)["still_absent"], \
        "the extension invented a method on a shell that has none"


# ------------------------------------------------------- what it looks like --
def _default_dark_wallpaper():
    m = re.search(r"^picture-uri-dark='file://([^']+)'", DESKTOP_DCONF.read_text(), re.M)
    assert m, "no default dark wallpaper in the desktop dconf defaults"
    return ART / (pathlib.Path(m.group(1)).stem + ".jpg")


def _cover(im, size):
    r = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    l, t = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((l, t, l + size[0], t + size[1]))


def _spread(im):
    a = np.asarray(im, dtype=float)
    return (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]).std()


def _treated(sigma, brightness):
    im = _cover(Image.open(_default_dark_wallpaper()).convert("RGB"), (1920, 1080))
    im = im.filter(ImageFilter.GaussianBlur(sigma))
    return ImageEnhance.Brightness(im).enhance(brightness)


def test_the_lowered_blur_actually_brings_the_wallpaper_back():
    """The claim the whole change rests on, measured on the real shipped file."""
    stock = _spread(_treated(SHELL_SIGMA, SHELL_BRIGHT))
    ours = _spread(_treated(10, 0.95))
    assert stock < 3.0, (
        "the stock treatment no longer flattens this wallpaper — if the artwork "
        f"changed, this whole extension may be unnecessary (spread {stock:.1f})")
    assert ours > stock * 1.8, (
        f"the lowered blur barely helps: spread {ours:.1f} vs {stock:.1f} stock")


def test_brightness_alone_would_not_have_done_it():
    """Recorded because it is the obvious cheap fix and it does not work."""
    assert _spread(_treated(SHELL_SIGMA, 1.0)) < _spread(_treated(10, 0.95)), \
        "if brightness alone now recovers the detail, prefer it — it needs no extension"


def test_the_clock_still_reads_against_it():
    """White text on the unlock dialog. Brighter wallpaper, same clock."""
    a = np.asarray(_treated(10, 0.95), dtype=float)
    lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    band = lum[250:470, 700:1220].mean()          # where GNOME draws time + date
    assert band < 110, f"too bright behind the clock for white text (mean {band:.1f})"


def test_the_greeter_shows_the_same_image_as_the_desktop():
    """brand-greeter bakes sysible-login.png into the shell theme gresource, so
    that file IS the login screen. It used to be separate art, and the login
    screen and the desktop visibly disagreed."""
    greeter = Image.open(GREETER_PNG).convert("RGB")
    wall = _cover(Image.open(_default_dark_wallpaper()).convert("RGB"), greeter.size)
    g = np.asarray(greeter.resize((320, 180), Image.LANCZOS), dtype=float)
    w = np.asarray(wall.resize((320, 180), Image.LANCZOS), dtype=float)
    rmse = float(np.sqrt(((g - w) ** 2).mean()))
    assert rmse < 2.0, (
        f"the greeter background is not the default wallpaper (rmse {rmse:.2f}). "
        "Regenerate it from the wallpaper named by picture-uri-dark.")
