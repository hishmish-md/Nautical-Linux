#!/usr/bin/python -I
"""Verify build 24 source files against the three signed package archives with Python 3.14+."""
import argparse
from hashlib import sha256
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile

URL = "https://github.com/hishmish-md/Nautical-Linux/releases/download/pacman-x86_64"
STEM = "nautical-online-0.1.0-24-source"
ARCHIVE = STEM + ".tar.gz"
SOURCE_SHA = "d50d27ee87abf1ed44bf15d5a445214683f0654608da4f664bf6b6d81bbcf11c"
KEY_SHA = "f946f4cabac913d953c7737c3cab058158ff5dec381903344479e561cb81550e"
SIGNER = "6B8C60CC7160056619ED750CE2E11BBAD7624097"
PACKAGES = {
    "nautical-handbook": "388686019d2295ceadf21aaf4269fc5a5ba4eab7cbfa1eeefb7e27622057ee06",
    "nautical-keyring": "1822ad8eebc4d0be422843a5a1db6eaa1effc9f4e7bb92aee06032fb64e6767d",
    "nautical-recovery": "ad9b1acde04cfe6e62f16d2aec488f1b9446b1e7c0040065e28a4dc88a1cc568",
}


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


def authenticate(work, source, name, digest, key):
    data = fetch(work, source, name)
    signature = fetch(work, source, name + ".sig")
    require(sha256(data.read_bytes()).hexdigest() == digest, f"Unexpected digest for {name}")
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
    archive = authenticate(work, args.local, ARCHIVE, SOURCE_SHA, key)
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
    require(len(files) == 51 and "README.md" in files, "Unexpected archive contents.")
    files.pop("README.md")
    armor = files.pop("nautical-builder.asc")[0]
    require(armor.startswith(b"-----BEGIN PGP PUBLIC KEY BLOCK-----"), "Expected a public key.")
    decoded = subprocess.run(["gpg", "--batch", "--homedir", work, "--no-options", "--dearmor"],
                             input=armor, stdout=subprocess.PIPE, check=True, timeout=30).stdout
    require(decoded == key.read_bytes(), "The archived public key differs from the installed key.")
    files["nautical-keyring/files/usr/share/pacman/keyrings/nautical.gpg"] = decoded, 0o644
    count = 0
    for component, digest in PACKAGES.items():
        filename = component + "-0.1.0-24-x86_64.pkg.tar.zst"
        path = authenticate(work, args.packages, filename, digest, key)
        recipe = files.pop(component + "/PKGBUILD")[0]
        with tarfile.open(path, "r:zst") as pkg:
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
    require(count == 47 and not files, "Payload file count mismatch.")
    print("PASS: four signed archives, three original recipes, 47 exact file contents and modes.")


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
