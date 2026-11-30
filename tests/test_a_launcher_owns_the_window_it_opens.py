"""Every launcher must be identifiable in the dock as the thing it launches.

Reported as "there is still no icon for that on the current ISO" for Install
Sysible Software. The icons were never missing: sysible-logo ships at every
hicolor size, it was in the built ISO, and 9000-sysible-system.hook.chroot
refreshes the icon cache. The entry was Terminal=true, and a Terminal=true
launcher does not own the window it opens -- the terminal emulator does, so the
window wore SysTerm's icon and name.

SysTerm takes --app-id and --icon (0.3.1) so a launcher can lend it an
identity. The binding that makes a desktop match window to launcher is
StartupWMClass against the program class, so the two values have to agree
exactly; nothing at runtime reports a mismatch, the icon is just wrong again.
"""
import re
import shlex
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APPS = ROOT / "live-build/config/includes.chroot/usr/share/applications"
ICONS = ROOT / "live-build/config/includes.chroot/usr/share/icons/hicolor"


def _entry(name):
    out = {}
    for line in (APPS / name).read_text().splitlines():
        if line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k] = v
    return out


ALL = sorted(p.name for p in APPS.glob("*.desktop"))


def test_the_installer_is_not_a_terminal_launcher_any_more():
    e = _entry("sysible-install.desktop")
    assert e.get("Terminal") == "false", \
        "Terminal=true again: the window belongs to the emulator and wears its icon"


def test_the_window_identity_matches_the_launcher_binding():
    """The whole fix is these two strings being equal. They are set in different
    places, and a mismatch shows up only as the wrong icon on somebody's desk."""
    e = _entry("sysible-install.desktop")
    argv = shlex.split(e["Exec"])
    assert "--app-id" in argv, "the window is not given an identity"
    app_id = argv[argv.index("--app-id") + 1]
    assert e.get("StartupWMClass") == app_id, \
        f"StartupWMClass={e.get('StartupWMClass')!r} does not match --app-id {app_id!r}"


def test_it_still_runs_the_installer_and_still_pauses():
    e = _entry("sysible-install.desktop")
    argv = shlex.split(e["Exec"])
    assert "-e" in argv, "SysTerm is opened with no command, so nothing installs"
    assert argv[argv.index("-e") + 1:] == ["install-sysible"], argv
    assert "SYSIBLE_INSTALLER_PAUSE=1" in argv, \
        "without it the window closes on top of the error it was meant to show"


def test_the_identity_options_come_before_the_command():
    """-e takes everything after it, so an option placed after it silently
    becomes an argument to install-sysible instead."""
    argv = shlex.split(_entry("sysible-install.desktop")["Exec"])
    assert argv.index("--app-id") < argv.index("-e")
    assert argv.index("--icon") < argv.index("-e")


def test_the_window_icon_is_one_that_actually_ships():
    argv = shlex.split(_entry("sysible-install.desktop")["Exec"])
    icon = argv[argv.index("--icon") + 1]
    found = list(ICONS.glob(f"*/apps/{icon}.*"))
    assert found, f"--icon {icon} names an icon this edition does not ship"


@pytest.mark.parametrize("name", ALL)
def test_every_launcher_names_an_icon(name):
    """The reported fault was assumed to be a missing icon. It was not -- but
    nothing checked, so there was no way to know that without looking."""
    assert _entry(name).get("Icon"), f"{name} names no icon at all"


@pytest.mark.parametrize("name", ALL)
def test_every_sysible_icon_a_launcher_asks_for_is_one_we_ship(name):
    """Only OUR icon names can be checked here. A launcher may legitimately ask
    for a stock freedesktop name -- sysible-tools.desktop uses
    system-software-install -- and those come from adwaita-icon-theme at install
    time, so there is nothing in this tree to check them against. Claiming
    otherwise would be a test that fails on correct launchers, which is worse
    than one that checks less."""
    icon = _entry(name).get("Icon", "")
    if not icon.startswith("sysible-"):
        pytest.skip(f"{icon!r} is a stock theme name, served by adwaita-icon-theme")
    assert list(ICONS.glob(f"*/apps/{icon}.*")), \
        f"{name} wants icon {icon!r} and nothing by that name is shipped"


@pytest.mark.parametrize("name", ALL)
def test_every_launcher_runs_something_that_exists(name):
    """A launcher pointing at a binary the ISO does not carry fails silently:
    the click does nothing at all, with no message anywhere."""
    argv = shlex.split(_entry(name)["Exec"])
    argv = [a for a in argv if "=" not in a]          # drop `env VAR=…`
    prog = next(a for a in argv if a not in ("env", "sh", "-c"))
    known = {"systerm", "install-sysible", "sysible-os-installer",
             "sysible-tools", "sysible-agent-enroll", "x-terminal-emulator"}
    assert prog in known, f"{name} runs {prog!r}, which this test does not know ships"
