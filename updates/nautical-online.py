#!/usr/bin/python -I
"""Opt in to signed Nautical updates on an installed x86_64 desktop."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

CONFIG = Path("/etc/pacman.conf")
RELEASE = Path("/usr/share/nautical/os-release")
REVISION = Path("/usr/share/nautical/source-revision")
SOURCE = "3a148f644b42c458408fe708da39e88c9748587a"
KEYRING = Path("/usr/share/pacman/keyrings/nautical.gpg")
KEY_HASH = "f946f4cabac913d953c7737c3cab058158ff5dec381903344479e561cb81550e"
SIGNER = "6B8C60CC7160056619ED750CE2E11BBAD7624097"
SERVER = "https://github.com/hishmish-md/Nautical-Linux/releases/download/pacman-polaris-x86_64"
PREVIOUS = "https://github.com/hishmish-md/Nautical-Linux/releases/download/pacman-x86_64"
LOCAL = "Include = /etc/pacman.d/nautical.conf\n"
BLOCK = (
    "# BEGIN Nautical online updates\n"
    "[nautical-online]\n"
    "SigLevel = Required TrustedOnly\n"
    f"Server = {SERVER}\n"
    "# END Nautical online updates\n\n"
)
OLD_BLOCK = BLOCK.replace(SERVER, PREVIOUS)
ENV = {"PATH": "/usr/bin", "LC_ALL": "C"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(name, *args):
    return subprocess.run(["/usr/bin/" + name, *args], env=ENV, stdin=subprocess.DEVNULL,
                          check=True, stdout=subprocess.PIPE, text=True, timeout=60).stdout


def installed():
    require("ID=nautical" in RELEASE.read_text().splitlines()
            and os.uname().machine == "x86_64" and not Path("/run/archiso/bootmnt").exists(),
            "Use an installed Nautical x86_64 system.")
    revision = REVISION.read_text().strip()
    identity = run("pacman", "-Q", "nautical-identity").strip()
    require((identity == "nautical-identity 0.1.0-24" and revision == SOURCE)
            or (identity == "nautical-identity 0.1.0-27" and re.fullmatch("[0-9a-f]{40}", revision)),
            "This setup helper targets Desktop build 24 or 27 with the official signing key.")
    root = run("findmnt", "--mountpoint", "/", "-no", "FSTYPE,FSROOT,OPTIONS").split()
    require(len(root) == 3 and root[:2] == ["btrfs", "/@"] and "rw" in root[2].split(","),
            "Boot the normal writable Nautical system before enabling updates.")


def verify():
    require(hashlib.sha256(KEYRING.read_bytes()).hexdigest() == KEY_HASH,
            "The installed Nautical public key differs. Check the current release instructions.")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        for index in ("nautical-online.db", "nautical-online.files"):
            data = Path(temp) / index
            for name in (index, index + ".sig"):
                run("curl", "-q", "--fail", "--silent", "--show-error", "--location",
                    "--proto", "=https", "--proto-redir", "=https", "--max-time", "45",
                    "--max-filesize", "4194304", "--output", Path(temp) / name,
                    SERVER + "/" + name)
            status = run("gpgv", "--keyring", KEYRING, "--weak-digest", "SHA1",
                         "--status-fd=1", str(data) + ".sig", data)
            require(f"[GNUPG:] VALIDSIG {SIGNER} " in status, "Unexpected index signer.")
    print(f"Both indexes verified against {SIGNER}.")


def validate(path, enabled, server_url=SERVER):
    def query(*args):
        return run("pacman-conf", "--config", path, *args).splitlines()
    paths = query("-v", "RootDir", "DBPath", "GPGDir", "Architecture")
    require(paths == ["RootDir = /", "DBPath = /var/lib/pacman/", "GPGDir = /etc/pacman.d/gnupg/",
                      "Architecture = x86_64"], "Custom pacman paths require manual review.")
    order = query("--repo-list")
    expected = ["core", "extra"] + (["nautical-online"] if enabled else []) + ["nautical"]
    require(order == expected, "Custom repository order requires manual review.")
    for repo in expected[2:]:
        server = server_url if repo == "nautical-online" else "file:///usr/share/nautical/repo"
        expected_lines = ["Server = " + server, "SigLevel = PackageRequired",
                          "SigLevel = PackageTrustedOnly", "SigLevel = DatabaseRequired",
                          "SigLevel = DatabaseTrustedOnly"]
        require(sorted(query("-r", repo, "-v", "Server", "SigLevel")) == sorted(expected_lines),
                "Unexpected repository or signature policy.")


def config_text(current, want):
    require(current.splitlines(keepends=True).count(LOCAL) == 1,
            "Review the offline repository include manually.")
    block = OLD_BLOCK if OLD_BLOCK + LOCAL in current else BLOCK
    active = block + LOCAL in current
    rest = current.replace(block + LOCAL, LOCAL, 1)
    require("[nautical-online]" not in rest and "# BEGIN Nautical online updates" not in rest,
            "Existing custom repository configuration requires manual review.")
    return active, rest.replace(LOCAL, BLOCK + LOCAL if want else LOCAL, 1)


def configure(action):
    change = action != "status"
    require(not change or os.geteuid() == 0, "Enable and disable require root.")
    want = action == "enable"
    if want:
        installed()
    with CONFIG.open("rb") as old:
        fcntl.flock(old, fcntl.LOCK_EX | fcntl.LOCK_NB)
        st = os.fstat(old.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid == st.st_gid == 0
                and not st.st_mode & 0o022 and st.st_nlink == 1 and not CONFIG.is_symlink(),
                "The pacman configuration needs manual review.")
        original = old.read()
        current = original.decode()
        active, updated = config_text(current, want)
        previous = OLD_BLOCK + LOCAL in current
        validate(CONFIG, active, PREVIOUS if previous else SERVER)
        if want:
            verify()
        if previous and not change:
            print("The earlier channel is enabled. Use enable to migrate to Polaris.")
            return
        if not change or current == updated:
            print("Online updates are " + ("enabled." if active else "disabled."))
            return
        require(not os.listxattr(CONFIG), "Use sudoedit to preserve custom file attributes.")
        with tempfile.NamedTemporaryFile(dir=CONFIG.parent, delete=False) as out:
            pending = Path(out.name)
        try:
            with pending.open("wb") as out:
                out.write(updated.encode())
                os.fchmod(out.fileno(), stat.S_IMODE(st.st_mode))
                out.flush()
                os.fsync(out.fileno())
            validate(pending, want)
            require(os.path.samestat(CONFIG.lstat(), st) and CONFIG.read_bytes() == original
                    and not Path("/var/lib/pacman/db.lck").exists(),
                    "Config changed or pacman is busy. Retry later.")
            os.replace(pending, CONFIG)
        finally:
            pending.unlink(missing_ok=True)
        print("Online updates " + ("enabled." if want else "disabled."))
        print("Run sudo pacman -Syu for a full upgrade.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "check", "enable", "disable"])
    args = parser.parse_args()
    try:
        if args.action == "check":
            verify()
        else:
            configure(args.action)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"Stopped: {exc}")
