#!/usr/bin/python -I
"""Test pacman against a disposable database, cache, keyring and loopback mirror."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

NAMES = ("nautical-handbook", "nautical-keyring", "nautical-recovery")
VERSION = "0.1.0-24"


def require(ok, what):
    if not ok:
        raise RuntimeError(what)


class Mirror(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def run(argv, fail=False):
    result = subprocess.run(argv, text=True, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=90, env={"PATH": "/usr/bin", "LC_ALL": "C"})
    if (result.returncode != 0) != fail:
        raise RuntimeError(f"{argv[0]} gave unexpected status {result.returncode}\n{result.stdout}")
    return result.stdout


def test(root, args, host):
    online = root / "public/online"
    local = root / "public/local"
    local.mkdir()
    source = args.installed / "usr/share/nautical/repo"
    for item in ("nautical.db", "nautical.db.sig"):
        shutil.copyfile(source / item, local / item)
    for item in ("core.db", "extra.db"):
        shutil.copyfile(args.sync / item, local / item)
    for package in NAMES:
        for tail in ("", ".sig"):
            name = f"{package}-{VERSION}-x86_64.pkg.tar.zst{tail}"
            require((source / name).read_bytes() == (online / name).read_bytes(), name)
            shutil.copyfile(source / name, local / name)
    workdir = root / "sandbox"
    workdir.mkdir()
    database = workdir / "db"
    cache = workdir / "cache"
    keydir = workdir / "keys"
    hooks = workdir / "hooks"
    target = workdir / "target"
    for folder in (database, cache, hooks, target):
        folder.mkdir()
    keydir.mkdir(mode=0o700)
    shutil.copytree(args.installed / "var/lib/pacman/local", database / "local")
    for name in NAMES:
        current = database / "local" / f"{name}-{VERSION}"
        prior = current.with_name(f"{name}-0.1.0-23")
        current.rename(prior)
        desc = prior / "desc"
        desc.write_text(desc.read_text().replace(VERSION, "0.1.0-23"))

    conf = workdir / "pacman.conf"
    conf.write_text(f"""[options]
Architecture = auto
ParallelDownloads = 5
DownloadUser = alpm
SigLevel = Required DatabaseOptional
[core]
Server = {host}/local
[extra]
Server = {host}/local
[nautical-online]
SigLevel = Required TrustedOnly
Server = {host}/online
[nautical]
SigLevel = Required DatabaseRequired
Server = {host}/local
""")
    key = ["pacman-key", "--config", conf, "--gpgdir", keydir]
    pac = ["pacman", "--config", conf, "--dbpath", database, "--root", target, "--cachedir", cache,
           "--logfile", workdir / "pacman.log", "--gpgdir", keydir, "--hookdir", hooks, "--noconfirm"]
    run(key + ["--init"])
    try:
        run(key + ["--populate-from", args.keys, "--populate", "nautical"])
        run(pac + ["-Syy"])
        print("PASS: fresh sync with a newly populated isolated keyring.")
        names = run(pac + ["-Slq", "nautical-online"]).splitlines()
        require(sorted(names) == list(NAMES), str(names))
        simulated = run(pac + ["-Sup", "--print-format", "%r/%n=%v"])
        for name in NAMES:
            require(f"nautical-online/{name}={VERSION}" in simulated.splitlines(), simulated)
        print("PASS: a simulated build 23 upgrade selects all three online packages.")
        run(pac + ["-Sw", *NAMES])
        for name in NAMES:
            item = f"{name}-{VERSION}-x86_64.pkg.tar.zst"
            require((cache / item).read_bytes() == (online / item).read_bytes(), item)
        print("PASS: pacman fetched all approved packages and verified signatures.")
        original = online / "nautical-online.db"
        raw = original.read_bytes()
        original.write_bytes(raw + b"altered")
        message = run(pac + ["-Syy"], fail=True)
        require("signature" in message.lower(), message)
        original.write_bytes(raw)
        run(pac + ["-Syy"])
        print("PASS: modified database rejected.")
        filename = f"{NAMES[0]}-{VERSION}-x86_64.pkg.tar.zst"
        (cache / filename).unlink()
        data = (online / filename).read_bytes()
        (online / filename).write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        message = run(pac + ["-Sw", NAMES[0]], fail=True)
        require(any(word in message.lower() for word in ("signature", "invalid", "corrupt")), message)
        (online / filename).write_bytes(data)
        print("PASS: modified package rejected.")
        # Accept only this transaction, with a read-only builder and an isolated target.
        plan = run(pac + ["-Sup", "--print-format", "%r/%n=%v"])
        upgrade = [line for line in plan.splitlines() if "/" in line and "=" in line]
        expected_plan = [f"nautical-online/{name}={VERSION}" for name in NAMES]
        require(sorted(upgrade) == sorted(expected_plan), plan)
        guarded = ["bwrap", "--ro-bind", "/", "/", "--bind", workdir, workdir,
                   "--dev", "/dev", "--proc", "/proc", "--unshare-pid", "--die-with-parent"]
        run(guarded + pac + ["-Su", "--noscriptlet"])
        require(sorted(run(pac + ["-Q", *NAMES]).splitlines()) ==
                sorted(f"{name} {VERSION}" for name in NAMES), "Unexpected installed versions")
        for installed in ("usr/bin/nautical-handbook", "usr/bin/nautical-recovery",
                          "usr/share/pacman/keyrings/nautical.gpg"):
            require((target / installed).is_file(), installed)
        print("PASS: isolated pacman transaction installed all three payloads into a disposable root.")
        # Stand in for a later, wider signed release using the original offline database.
        for ext in (".db", ".db.sig"):
            shutil.copyfile(local / ("nautical" + ext), online / ("nautical-online" + ext))
        run(pac + ["-Syy"])
        expanded = run(pac + ["-Slq", "nautical-online"]).splitlines()
        expected = run(pac + ["-Slq", "nautical"]).splitlines()
        require(sorted(expanded) == sorted(expected) and len(expanded) > len(NAMES), str(expanded))
        print(f"PASS: same client configuration accepts a later signed {len(expanded)}-package index.")
    finally:
        subprocess.run(["gpgconf", "--homedir", keydir, "--kill", "gpg-agent"], check=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("feed", "installed", "sync", "keys"):
        parser.add_argument(item, type=Path)
    args = parser.parse_args()
    require(os.geteuid() == 0, "Use a disposable Arch builder.")
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        path = Path(tmp)
        path.chmod(0o711)
        public = path / "public"
        public.mkdir()
        shutil.copytree(args.feed, public / "online")
        handler = functools.partial(Mirror, directory=str(public))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                test(path, args, f"http://127.0.0.1:{server.server_port}")
            finally:
                server.shutdown()
