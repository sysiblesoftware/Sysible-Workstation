"""The installer must not offer what the machine cannot deliver.

The Optional-apps page used to offer the SLOP gateway and the three standalone
apps. Ticking one installed a marker package, and
sysible-platform-installer.service ran install-sysible on the first boot --
ordered Before=display-manager.service, with TimeoutStartSec=150.

Once the ISO stopped carrying the container images -- and iso.yml FAILS the build
if a platform payload reappears -- that first boot had to clone the platform from
GitHub and build nine containers from Docker Hub. That cannot happen in 150
seconds. systemd killed it, the greeter appeared, and the next boot retried under
the same cap. The choice was recorded and then never honoured, on any networked
host, ever.

Reported as: "If I choose slop on workstation or server install then what is the
point of having a sysible-install command? I still have to install everything
and sysiblectl start all isn't starting what was installed during the initial
install."

So the whole mechanism is gone, and `sudo install-sysible` is the one way to
install the platform: interactive, shows progress, re-runnable, not racing a
greeter. These tests stop the page quietly regrowing a promise it cannot keep.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
YAML = ROOT / "live-build/config/includes.chroot/etc/calamares/netinstall-optional-apps.yaml"
PACKAGES = ROOT / "packages"
BUILD = ROOT / "live-build/build.sh"

PLATFORM_PKGS = ["sysible-app-slop", "sysible-app-controller",
                 "sysible-app-slep", "sysible-app-connect",
                 "sysible-platform-installer"]


def _yaml_text():
    return YAML.read_text(encoding="utf-8")


def _offered_packages():
    """Package names the page would install, ignoring comments."""
    out = []
    for line in _yaml_text().splitlines():
        body = line.split("#", 1)[0]
        m = re.match(r"\s*-\s+([a-z0-9][a-z0-9.+-]*)\s*$", body)
        if m:
            out.append(m.group(1))
    return out


@pytest.mark.parametrize("pkg", PLATFORM_PKGS)
def test_the_page_does_not_offer_a_platform_package(pkg):
    assert pkg not in _offered_packages(), (
        f"the Optional-apps page offers {pkg!r} again. Ticking it records a choice "
        "that the first boot cannot carry out -- the platform has to be cloned and "
        "built, which does not fit in the 150s greeter gate. Install the platform "
        "with `sudo install-sysible` instead."
    )


@pytest.mark.parametrize("pkg", PLATFORM_PKGS)
def test_the_marker_packages_are_gone_from_the_tree(pkg):
    """Leaving them buildable means they can still be apt-installed, which
    reinstates the same first-boot service and the same dead end."""
    hits = [p for p in PACKAGES.rglob("debian/control")
            if re.search(rf"^Package: {re.escape(pkg)}$", p.read_text(encoding="utf-8"), re.M)]
    assert not hits, f"{pkg} is still built by {[str(h.parent.parent) for h in hits]}"


def test_the_page_still_offers_the_vendor_tools():
    """The page has a real job: single apt packages from vendor repositories
    sysible-release already configured. Emptying it entirely would be the wrong
    correction."""
    offered = _offered_packages()
    assert offered, "the Optional-apps page offers nothing at all"
    for expected in ("code", "terraform"):
        assert expected in offered, (
            f"{expected!r} is no longer offered; removing the platform groups was "
            "not supposed to take the vendor tools with them."
        )


def test_the_page_says_why_the_platform_is_not_here():
    """A future reader will otherwise 'fix' the omission by adding the groups
    back, and land exactly where this started."""
    t = _yaml_text()
    assert "install-sysible" in t, \
        "the page does not point at install-sysible as the way to get the platform"
    assert re.search(r"150", t), \
        "the page does not record the timeout that made the old mechanism unusable"


def test_the_build_no_longer_holds_platform_packages_out_of_the_image():
    """build.sh deleted these from packages.chroot so they could not be installed
    on every machine. With the packages gone the list should be gone too -- a
    stale `rm -f` of something that is never built reads as if it still exists."""
    body = BUILD.read_text(encoding="utf-8")
    m = re.search(r"for _optin in (.+?); do", body, re.S)
    assert m, "build.sh no longer has the opt-in exclusion loop"
    for pkg in PLATFORM_PKGS:
        assert pkg not in m.group(1), f"build.sh still excludes {pkg}, which is not built"
    assert "sysible-obsidian-installer" in m.group(1), (
        "the Obsidian helper must still be held out of the image -- its first-boot "
        "service installs a proprietary application nobody ticked."
    )
