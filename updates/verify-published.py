#!/usr/bin/python -I
"""Read-only acceptance test for the official build 27 pacman release assets."""
import argparse
import base64
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

BASE = "https://github.com/hishmish-md/Nautical-Linux/releases/download/pacman-polaris-x86_64"
SIGNER = "6B8C60CC7160056619ED750CE2E11BBAD7624097"
KEY_HASH = "f946f4cabac913d953c7737c3cab058158ff5dec381903344479e561cb81550e"
PACKAGES = ("nautical-handbook", "nautical-keyring", "nautical-recovery")
INDEXES = {"nautical-online.db", "nautical-online.files"}
VERSION = "0.1.0-27"
HELPER = "nautical-online.py"
HELPER_HASH = "280c6cae1a452be4c748e562d03d837a7aaf61b87199d8e9b484a5cbb7364b37"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def package(name):
    return f"{name}-{VERSION}-x86_64.pkg.tar.zst"


def acquire(source, directory, name):
    path = directory / name
    if source:
        local = source / name
        require(local.is_file() and not local.is_symlink(), f"Unexpected file {name}")
        shutil.copyfile(local, path)
    else:
        subprocess.run(["curl", "-q", "--silent", "--show-error", "--fail", "--location",
                        "--proto", "=https", "--proto-redir", "=https", "--max-time", "45",
                        "--max-filesize", "4194304", "--output", path, BASE + "/" + name],
                       check=True, timeout=60)
    require(0 < path.stat().st_size <= 4194304, f"Unexpected size of {name}")


def verify(ring, path):
    status = subprocess.run(["gpgv", "--keyring", ring, "--weak-digest", "SHA1",
                             "--status-fd=1", str(path) + ".sig", path],
                            stdout=subprocess.PIPE, text=True, check=True, timeout=30).stdout
    require(f"[GNUPG:] VALIDSIG {SIGNER} " in status, f"Signer mismatch for {path.name}")


def check_index(path):
    expected = {f"{name}-{VERSION}/desc": name for name in PACKAGES}
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            if member.isdir():
                continue
            require(member.isreg() and member.size < 65536, f"Unexpected archive member {member.name}")
            if member.name.endswith("/files") and path.name.endswith(".files"):
                continue
            require(member.name in expected, f"Unexpected package record {member.name}")
            name = expected.pop(member.name)
            data = archive.extractfile(member).read().decode("utf-8")
            filename = package(name)
            fields = {
                "NAME": name, "VERSION": VERSION, "ARCH": "x86_64", "FILENAME": filename,
                "CSIZE": str((path.parent / filename).stat().st_size),
                "SHA256SUM": digest(path.parent / filename), "LICENSE": "Apache-2.0",
                "PGPSIG": base64.b64encode((path.parent / (filename + ".sig")).read_bytes()).decode(),
            }
            for field, value in fields.items():
                require(data.count(f"%{field}%\n") == 1 and f"%{field}%\n{value}\n" in data,
                        f"{path.name} has inconsistent {field} for {name}")
    require(not expected, f"Missing records in {path.name}")


def check(directory, local, ring):
    require(digest(ring) == KEY_HASH, "Unexpected public keyring. Stop and check its origin.")
    payloads = INDEXES | {HELPER} | {package(name) for name in PACKAGES}
    assets = payloads | {name + ".sig" for name in payloads}
    manifest = directory / "SHA256SUMS"
    if local:
        require({p.name for p in local.iterdir()} == assets | {"SHA256SUMS", "SHA256SUMS.sig"},
                "Staged feed contains an extra or missing asset.")
    for name in ("SHA256SUMS", "SHA256SUMS.sig"):
        acquire(local, directory, name)
    verify(ring, manifest)
    hashes = {}
    for line in manifest.read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  ([\w.-]+)", line)
        require(match and match[2] not in hashes, "Malformed or duplicate manifest entry.")
        hashes[match[2]] = match[1]
    require(set(hashes) == assets, "Unexpected contents of the signed manifest.")
    for name in sorted(assets):
        acquire(local, directory, name)
        require(digest(directory / name) == hashes[name], f"Digest mismatch for {name}")
    for name in sorted(payloads):
        verify(ring, directory / name)
    require(hashes[HELPER] == HELPER_HASH, "Unexpected client setup helper.")
    for name in INDEXES:
        check_index(directory / name)
    print("PASS: 14 assets, 7 valid signatures, 12 checksums, 3 exact packages and both indexes.")
    print("Verified source:", local.resolve() if local else BASE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--github", action="store_true", help="Fetch assets without credentials.")
    sources.add_argument("--local", type=Path, help="Verify a private staging directory.")
    parser.add_argument("--keyring", type=Path,
                        default=Path("/usr/share/pacman/keyrings/nautical.gpg"))
    options = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as home:
            check(Path(home), options.local, options.keyring.resolve())
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        sys.exit(f"Verification failed: {exc}")
