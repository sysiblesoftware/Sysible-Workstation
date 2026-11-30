"""The installer must upgrade the machine, not leave it to the first login.

Asked for as "There should be a way for the user to install and update all the
tools during installation and not have to do an apt update apt upgrade later.
Windows and ubuntu do this", then "The update during install is available in
raspbian, ubuntu, and other distros. It should be available here."

THIS EDITION HAD NO SUCH QUESTION AT ALL, and that is the thing worth recording.
Server installs with debian-installer and ships includes.binary/ -- preseed.cfg,
sysible-ask-tools, the debconf templates -- so it asks, and now sets d-i's own
pkgsel/upgrade. Workstation has NO includes.binary whatsoever, because it
installs with Calamares. So "I wasn't prompted" on a Workstation was not a
question failing to display; there was nothing to display, and
/var/log/sysible-ask-tools.log does not exist on this edition because the asker
was never on the image. One feature, two installers, two implementations.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "live-build/config/hooks/normal/9350-sysible-calamares-updates.hook.chroot"
REMOVEUSER = ROOT / "live-build/config/hooks/normal/9200-sysible-calamares-removeuser.hook.chroot"


def _hook():
    return HOOK.read_text()


def test_the_hook_ships_and_runs():
    assert HOOK.is_file(), "nothing upgrades the system during a Workstation install"
    assert HOOK.stat().st_mode & 0o111, "live-build runs hooks; a non-executable one is skipped"


def test_it_is_valid_posix_sh():
    import subprocess
    r = subprocess.run(["sh", "-n", str(HOOK)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_it_actually_upgrades():
    t = _hook()
    assert "apt-get update" in t and "dist-upgrade" in t, \
        "the job does not upgrade anything"


def test_it_cannot_fail_the_install():
    """An upgrade is a convenience. Calamares exec modules are critical: one that
    fails takes the whole install with it and leaves a half-written target. An
    unreachable mirror must cost the operator an up-to-date system, never their
    installation."""
    t = _hook()
    script = t[t.index("script:"):t.index("YAML", t.index("script:"))]
    # NOT `"exit 0" in script`: that passed while an exit 7 sat three lines above
    # it, because the script legitimately has more than one exit. Found by
    # mutating this very job and watching the test shrug.
    bad = re.findall(r"exit\s+([1-9]\d*)", script)
    assert not bad, f"the job can exit non-zero (exit {', '.join(bad)}) and fail the install"
    assert script.rstrip().endswith("exit 0"), "the job does not end in exit 0"
    assert "|| echo" in script or "|| true" in script, \
        "a failing apt step is not tolerated"
    for step in ("apt-get -y autoremove", "apt-get clean"):
        i = script.find(step)
        if i != -1:
            assert "|| true" in script[i:i + 120], f"{step} can fail the install"


def test_the_packages_module_was_not_used_instead():
    """Calamares' packages module would do this natively and is exactly the trap:
    it is an exec module, so apt failing fails the install. If someone swaps to
    it for tidiness, this is the reason not to."""
    assert "packages module" in _hook() or "packages MODULE" in _hook(), \
        "the reasoning for not using the packages module is not recorded"


def test_it_is_wired_into_the_sequence_and_the_build_fails_if_not():
    """A job that is written to disk and never referenced is an installer that
    silently never upgrades -- indistinguishable from before the change."""
    t = _hook()
    assert "shellprocess@updates" in t
    assert re.search(r'grep -q .shellprocess@updates.*settings\.conf', t), \
        "nothing verifies the wiring took"
    assert "exit 1" in t, "a wiring failure does not fail the build"


def test_it_uses_the_same_anchor_as_the_job_that_already_works():
    """9200 splices after the SECOND '- users' line, the first being the
    interactive page. Inventing a different anchor here would mean two hooks
    editing one file by two different rules."""
    mine = re.search(r'n == (\d+)', _hook())
    theirs = re.search(r'n == (\d+)', REMOVEUSER.read_text())
    assert mine and theirs and mine.group(1) == theirs.group(1), \
        "this hook anchors somewhere else in settings.conf than 9200 does"


def test_it_leaves_a_log_on_the_installed_machine():
    """Otherwise the result vanishes with the installer's console and nobody can
    tell an upgrade that ran from one that was skipped."""
    assert "/var/log/sysible-install-upgrade.log" in _hook()


def test_this_edition_still_has_no_debian_installer_questions():
    """If includes.binary ever appears here, this edition has two installers'
    worth of update machinery and they need reconciling, not both running."""
    assert not (ROOT / "live-build/config/includes.binary").exists(), \
        "includes.binary appeared on Workstation — reconcile with the Calamares job"


def test_the_build_refuses_to_ship_an_installer_that_never_upgrades():
    """Shipping the job and shipping a job that RUNS are different claims, and
    the difference is the whole failure mode: a module on disk that nothing
    references looks exactly like the feature working."""
    v = (ROOT / "live-build/config/hooks/normal/9500-sysible-verify.hook.chroot").read_text()
    assert "shellprocess@updates" in v, \
        "the build would happily produce an ISO whose installer never upgrades"
    assert "exec sequence" in v, "it checks the file exists but not that it is wired"
