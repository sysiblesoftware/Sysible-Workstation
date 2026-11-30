"""First-boot units must not print to the console a person is logged into.

Reported from a running Server: output appearing on top of a shell in use --

    root@sysible-server:/opt# ls
    containerd  sysible-src
    root@sysible-server:/opt#   Starting sysstat-collect.service ...
    [  OK  ] Finished sysible-tools-firstboot.service ...

StandardOutput=journal+console sends a unit's own output to /dev/console, which
once a getty is running is somebody's terminal. The journal keeps everything and
each first-boot script writes its own /var/log/sysible-*.log, so +console buys
nothing and costs the operator their screen.

The second half of that report was systemd's OWN status lines, which are
governed by `quiet` on the kernel command line rather than by any unit. This
edition is not affected: its GRUB drop-in appends to GRUB_CMDLINE_LINUX_DEFAULT
and so keeps Debian's default. The Server edition assigned the variable instead
and lost it. The test below pins the appending form so this edition cannot
acquire the same bug by someone "tidying" it.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
UNITDIR = ROOT / "live-build/config/includes.chroot/usr/lib/systemd/system"
GRUBDIR = ROOT / "live-build/config/includes.chroot/etc/default/grub.d"


def test_no_unit_writes_to_the_console():
    noisy = []
    for f in sorted(UNITDIR.glob("*.service")):
        for l in f.read_text(encoding="utf-8").splitlines():
            if re.match(r"^Standard(Output|Error)=.*console", l):
                noisy.append("  %s: %s" % (f.name, l))
    assert not noisy, (
        "these units write to a logged-in operator's terminal:\n%s" % "\n".join(noisy))


def test_the_kernel_command_line_keeps_what_debian_set():
    """Append, never assign. Assigning is how Server lost `quiet`."""
    checked = 0
    for f in sorted(GRUBDIR.glob("*.cfg")):
        for m in re.finditer(r'^GRUB_CMDLINE_LINUX_DEFAULT="([^"]*)"',
                             f.read_text(encoding="utf-8"), re.M):
            checked += 1
            val = m.group(1)
            assert "$GRUB_CMDLINE_LINUX_DEFAULT" in val or "quiet" in val.split(), (
                '%s sets GRUB_CMDLINE_LINUX_DEFAULT="%s" — it neither appends to '
                "the existing value nor contains `quiet`, so Debian's default is "
                "discarded and systemd status lines print over a live shell."
                % (f.name, val))
    assert checked, "no GRUB command line is set in this edition at all"
