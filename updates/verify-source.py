#!/usr/bin/python -I
"""Verify build 27 source files against the three signed package archives with Python 3.14+."""
import argparse
from hashlib import sha256
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile

URL = "https://github.com/hishmish-md/Nautical-Linux/releases/download/pacman-polaris-x86_64"
STEM = "nautical-online-0.1.0-27-source"
ARCHIVE = STEM + ".tar.gz"
KEY_SHA = "f946f4cabac913d953c7737c3cab058158ff5dec381903344479e561cb81550e"
SIGNER = "6B8C60CC7160056619ED750CE2E11BBAD7624097"
PACKAGES = ("nautical-handbook", "nautical-keyring", "nautical-recovery")


def require(valid, message):
    if not valid:
        raise ValueError(message)


def fetch(work, source, name):
    dest = work / name
    if source:
        item = source / name
        require(item.is_file() and not item.is_symlink(), f"Missing regular file {name}")
        shutil.copyfile(item, dest)
    else:
        subprocess.run(["curl", "-q", "--silent", "--show-error", "--fail", "--location",
                        "--proto", "=https", "--proto-redir", "=https", "--max-time", "45",
                        "--max-filesize", "4194304", "--output", dest, URL + "/" + name],
                       check=True, timeout=60)
    return dest


def authenticate(work, source, name, key):
    data = fetch(work, source, name)
    signature = fetch(work, source, name + ".sig")
    require(0 < data.stat().st_size <= 4194304, f"Unexpected size for {name}")
    status = subprocess.run(["gpgv", "--keyring", key, "--weak-digest", "SHA1", "--status-fd=1",
                             signature, data], stdout=subprocess.PIPE, text=True,
                            check=True, timeout=30).stdout
    require(f"[GNUPG:] VALIDSIG {SIGNER} " in status, f"Signer mismatch for {name}")
    return data


def run(work, args):
    key = args.keyring.resolve()
    require(sha256(key.read_bytes()).hexdigest() == KEY_SHA, "Unexpected Nautical keyring.")
    if args.local:
        require({p.name for p in args.local.iterdir()} == {ARCHIVE, ARCHIVE + ".sig"},
                "The source folder should contain the archive and its signature only.")
    archive = authenticate(work, args.local, ARCHIVE, key)
    files = {}
    with tarfile.open(archive, "r:gz") as src:
        for member in src:
            name = member.name.removeprefix(STEM + "/")
            require(member.name != name and member.isreg() and member.size < 1048576
                    and member.mode in (0o644, 0o755) and not name.startswith("/")
                    and ".." not in PurePosixPath(name).parts and name not in files,
                    f"Unexpected archive member {member.name}")
            data = src.extractfile(member).read()
            require("\0" not in data.decode("utf-8"), f"Unexpected binary data in {name}")
            files[name] = data, member.mode
    require(len(files) >= 57 and "README.md" in files, "Unexpected archive contents.")
    files.pop("README.md")
    armor = files.pop("nautical-builder.asc")[0]
    require(armor.startswith(b"-----BEGIN PGP PUBLIC KEY BLOCK-----"), "Expected a public key.")
    decoded = subprocess.run(["gpg", "--batch", "--homedir", work, "--no-options", "--dearmor"],
                             input=armor, stdout=subprocess.PIPE, check=True, timeout=30).stdout
    require(decoded == key.read_bytes(), "The archived public key differs from the installed key.")
    files["nautical-keyring/files/usr/share/pacman/keyrings/nautical.gpg"] = decoded, 0o644
    count = 0
    for component in PACKAGES:
        filename = component + "-0.1.0-27-x86_64.pkg.tar.zst"
        path = authenticate(work, args.packages, filename, key)
        recipe = files.pop(component + "/PKGBUILD")[0]
        with tarfile.open(path, "r:zst") as pkg:
            metadata = pkg.extractfile(".PKGINFO").read().splitlines()
            for field in (f"pkgname = {component}", "pkgver = 0.1.0-27", "arch = x86_64", "license = Apache-2.0"):
                require(field.encode() in metadata, f"Unexpected metadata for {component}")
            for label in ("LICENSE", "NOTICE"):
                require(files[f"{component}/files/usr/share/licenses/{component}/{label}"][0],
                        f"Missing {label} for {component}")
            info = pkg.extractfile(".BUILDINFO").read().splitlines()
            require(b"pkgbuild_sha256sum = " + sha256(recipe).hexdigest().encode() in info,
                    f"PKGBUILD mismatch for {component}")
            for member in pkg:
                if member.isdir() or member.name in (".PKGINFO", ".BUILDINFO", ".MTREE"):
                    continue
                name = component + "/files/" + member.name
                require(member.isreg() and files.pop(name) == (pkg.extractfile(member).read(), member.mode),
                        f"Content or permission mismatch for {name}")
                count += 1
    require(count >= 53 and not files, "Payload file count mismatch.")
    print(f"PASS: four signed archives, three original recipes, {count} exact file contents and modes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--local", type=Path, help="Source archive directory")
    mode.add_argument("--github", action="store_true", help="Fetch without credentials")
    parser.add_argument("--packages", type=Path, help="Directory of signed packages for local tests")
    parser.add_argument("--keyring", type=Path, default=Path("/usr/share/pacman/keyrings/nautical.gpg"))
    args = parser.parse_args()
    if bool(args.local) != bool(args.packages):
        parser.error("Use --local and --packages together, or --github on its own.")
    if sys.version_info < (3, 14):
        parser.error("Python 3.14 or newer with zstd support is required.")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp), args)
    except (OSError, ValueError, KeyError, tarfile.TarError, subprocess.SubprocessError) as exc:
        sys.exit(f"Verification failed: {exc}")
