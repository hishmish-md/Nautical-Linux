#!/usr/bin/python -I
"""Exercise the opt-in client on disposable copies, with no network calls."""
from contextlib import redirect_stdout
import importlib.util
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
FEED, POLICY, RING = map(Path, sys.argv[1:4])
spec = importlib.util.spec_from_file_location("online", HERE / "nautical-online.py")
online = importlib.util.module_from_spec(spec)
spec.loader.exec_module(online)
real_run = online.run
local = online.LOCAL



class ClientTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        for filename in ("mirrorlist", "nautical.conf"):
            shutil.copyfile(POLICY.parent / "pacman.d" / filename, self.dir / filename)
        online.CONFIG = self.dir / "pacman.conf"
        self.original = POLICY.read_text().replace("/etc/pacman.d/", str(self.dir) + "/")
        online.CONFIG.write_text(self.original)
        online.LOCAL = local.replace("/etc/pacman.d/", str(self.dir) + "/")
        online.KEYRING = RING.resolve()
        self.broken = None
        self.urls = []
        online.run = self.run_local
        online.RELEASE = self.dir / "os-release"
        online.RELEASE.write_text("ID=nautical\n")
        online.REVISION = self.dir / "source-revision"
        online.REVISION.write_text(online.SOURCE)
        self.root = "btrfs /@ rw,compress=zstd"
        self.identity = "nautical-identity 0.1.0-24"

    def run_local(self, program, *args):
        if program == "findmnt":
            return self.root
        if program == "pacman":
            self.assertEqual(args, ("-Q", "nautical-identity"))
            return self.identity
        if program != "curl":
            self.assertIn(program, ("pacman-conf", "gpgv"))
            return real_run(program, *args)
        url = args[-1]
        self.urls.append(url)
        self.assertTrue(url.startswith(online.SERVER + "/nautical-online."))
        dest = args[args.index("--output") + 1]
        shutil.copyfile(FEED / dest.name, dest)
        if dest.name == self.broken:
            with dest.open("ab") as f:
                f.write(b"bad")
        return ""

    def test_opt_in_and_revert(self):
        before = online.CONFIG.stat().st_mode
        online.configure("status")
        online.configure("enable")
        self.assertEqual(len(self.urls), 4)
        enabled = online.CONFIG.read_text()
        self.assertIn(online.BLOCK + online.LOCAL, enabled)
        self.assertEqual(before, online.CONFIG.stat().st_mode)
        online.configure("enable")
        self.assertEqual(online.CONFIG.read_text(), enabled)
        online.configure("disable")
        online.configure("disable")
        self.assertEqual(online.CONFIG.read_text(), self.original)
        self.assertEqual(len(self.urls), 8)

    def test_tampering(self):
        for name in ["nautical-online.db", "nautical-online.files"]:
            self.broken = name
            with self.assertRaises(subprocess.CalledProcessError):
                online.configure("enable")
            self.assertEqual(online.CONFIG.read_text(), self.original)

    def test_wrong_key(self):
        online.KEYRING = self.dir / "mirrorlist"
        with self.assertRaisesRegex(ValueError, "public key"):
            online.configure("enable")
        self.assertFalse(self.urls)
        self.assertEqual(online.CONFIG.read_text(), self.original)

    def test_custom_policy(self):
        policy = self.dir / "nautical.conf"
        policy.write_text(policy.read_text().replace("Required DatabaseRequired", "Optional TrustAll"))
        with self.assertRaisesRegex(ValueError, "signature policy"):
            online.configure("enable")
        self.assertFalse(self.urls)
        self.assertEqual(online.CONFIG.read_text(), self.original)

    def test_manual_edits(self):
        for text in (self.original * 2, self.original.replace(online.LOCAL, ""),
                     self.original + "[nautical-online]\n"):
            with self.assertRaises(ValueError):
                online.config_text(text, True)

    def test_non_default_root(self):
        self.root = "btrfs /@/.snapshots/1/snapshot ro"
        with self.assertRaisesRegex(ValueError, "writable"):
            online.configure("enable")
        self.assertFalse(self.urls)

    def test_build_27(self):
        self.identity = "nautical-identity 0.1.0-27"
        online.REVISION.write_text("c" * 40)
        online.configure("enable")
        self.assertIn(online.BLOCK, online.CONFIG.read_text())
        online.configure("disable")
        self.assertEqual(online.CONFIG.read_text(), self.original)
        online.REVISION.write_text("unversioned")
        with self.assertRaisesRegex(ValueError, "build 24 or 27"):
            online.configure("enable")

    def test_migrate_previous(self):
        old = self.original.replace(online.LOCAL, online.OLD_BLOCK + online.LOCAL)
        online.CONFIG.write_text(old)
        online.configure("status")
        self.assertEqual(online.CONFIG.read_text(), old)
        self.broken = "nautical-online.db"
        with self.assertRaises(subprocess.CalledProcessError):
            online.configure("enable")
        self.assertEqual(online.CONFIG.read_text(), old)
        self.broken = None
        online.configure("enable")
        self.assertEqual(online.CONFIG.read_text(), old.replace(online.OLD_BLOCK, online.BLOCK))
        online.configure("disable")
        self.assertEqual(online.CONFIG.read_text(), self.original)

    def test_wrong_build(self):
        self.identity = "nautical-identity 0.1.0-23"
        with self.assertRaisesRegex(ValueError, "build 24"):
            online.configure("enable")
        self.identity = "nautical-identity 0.1.0-24"
        online.REVISION.write_text("custom")
        with self.assertRaisesRegex(ValueError, "build 24"):
            online.configure("enable")
        self.assertFalse(self.urls)


if __name__ == "__main__":
    if len(sys.argv) != 4 or os.geteuid() != 0:
        raise SystemExit("Usage on a disposable builder: verify-client.py FEED INSTALLED_PACMAN_CONF PUBLIC_KEYRING")
    with redirect_stdout(StringIO()):
        unittest.main(argv=sys.argv[:1], verbosity=2)
