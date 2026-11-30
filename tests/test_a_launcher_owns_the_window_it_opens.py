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
import subprocess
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


# --- the build-time verifier and this launcher must agree --------------------

VERIFY = ROOT / "live-build/config/hooks/normal/9500-sysible-verify.hook.chroot"


def test_the_build_verifier_accepts_the_launcher_we_actually_ship():
    """Run 9500's OWN rule against the shipped Exec, rather than restating it.

    This exists because the two disagreed and only the slow check noticed.
    9500 pins the launcher's Exec shape; the SysTerm change rewrote that Exec;
    the tests added with it asserted the .desktop's shape and knew nothing about
    9500. Everything was green here and the ISO died 17 minutes in with

        SYSIBLE-VERIFY FATAL: sysible-install.desktop should start the menu

    A Python restatement of the rule would have had the same blind spot, so the
    rule is extracted and executed."""
    text = VERIFY.read_text()
    start = text.index("_cmd=$_e")
    end = text.index("not '$_e'\"", start)
    rule = text[start:text.index("\n", end) + 1]

    exec_line = _entry("sysible-install.desktop")["Exec"]
    script = 'fail() { echo "$1" >&2; exit 1; }\n_e="$1"\n' + rule + '\nexit 0\n'
    r = subprocess.run(["sh", "-c", script, "_", exec_line],
                       capture_output=True, text=True)
    assert r.returncode == 0, (
        "9500 would fail the build on the launcher this edition ships.\n"
        f"  Exec: {exec_line}\n  says: {r.stderr.strip()}")


def test_the_verifier_still_rejects_something_that_is_not_the_installer():
    """The rule must not have been widened into uselessness while being taught
    the new shape -- a launcher that runs anything else has to still fail."""
    text = VERIFY.read_text()
    start = text.index("_cmd=$_e")
    end = text.index("not '$_e'\"", start)
    rule = text[start:text.index("\n", end) + 1]
    script = 'fail() { echo "$1" >&2; exit 1; }\n_e="$1"\n' + rule + '\nexit 0\n'
    for bad in ("env FOO=1 systerm --app-id x -e rm",
                "systerm --app-id x",
                "bash -c install-sysible",
                "install-sysible --uninstall"):
        r = subprocess.run(["sh", "-c", script, "_", bad], capture_output=True, text=True)
        assert r.returncode != 0, f"9500 accepts a launcher it should reject: {bad!r}"
