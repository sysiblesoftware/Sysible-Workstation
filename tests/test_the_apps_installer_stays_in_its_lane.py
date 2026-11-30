"""install-sysible installs the Sysible apps, and not other people's software."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


# --- the apps installer does not install third-party licensed software -------

def _cli_code():
    p = ROOT / "packages/sysible-cli/install-sysible"
    out, buf = [], ""
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("#"):
            continue
        buf += line
        if buf.rstrip().endswith("\\"):
            buf = buf.rstrip()[:-1]
            continue
        out.append(buf)
        buf = ""
    return "\n".join(out)


def test_install_sysible_does_not_install_the_optional_tools():
    """It installs the Sysible apps. The tools have their own question and unit.

    /etc/sysible/tools.wanted records what the operator picked during the
    install, and sysible-tools-firstboot.service installs exactly that, ordered
    After=sysible-apps-firstboot. Doing it again from here was a second decision
    nobody asked for -- and it ran inside the apps unit's budget: on the first
    real Server boot it pulled 37.7 MB of terraform and was 188 MB into vault
    when systemd killed the unit, so the duplicate consumed the window the apps
    needed and the apps did not install. The dedicated unit installed all seven
    afterwards regardless, which is how the operator came to run sysible-install
    by hand and be told "already installed" seven times.
    """
    code = _cli_code()
    import re as _re
    calls = [l for l in code.splitlines()
             if _re.search(r"\bsysible-tools\s+install\b", l)]
    assert not calls, (
        "install-sysible installs the optional tools again: %s. That is "
        "sysible-tools-firstboot.service's job." % calls)


def test_it_does_not_accept_a_commercial_licence_on_the_operators_behalf():
    """SYSIBLE_TOOLS_ASSUME_YES=1 auto-accepted BUSL-1.1.

    HashiCorp's Business Source License is not open source. Accepting it
    silently, as a side effect of installing unrelated container apps, is not a
    decision this script gets to make -- whatever "SLOP is the everything
    install" was meant to mean. sysible-tools asks properly when a person runs
    it, and the installer's own question asks before that.
    """
    code = _cli_code()
    assert "SYSIBLE_TOOLS_ASSUME_YES" not in code, (
        "install-sysible sets SYSIBLE_TOOLS_ASSUME_YES, which accepts BUSL-1.1 "
        "without asking the operator")


def test_it_still_tells_the_operator_where_the_tools_live():
    """Removing the behaviour must not remove the signpost."""
    body = (ROOT / "packages/sysible-cli/install-sysible").read_text(encoding="utf-8")
    assert "sysible-tools" in body, (
        "nothing points the operator at sysible-tools any more, so optional "
        "software becomes undiscoverable")
