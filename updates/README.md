# Signed Nautical updates

The optional [pacman channel](https://github.com/hishmish-md/Nautical-Linux/releases/tag/pacman-polaris-x86_64) is for **official Nautical Desktop 0.1.0-24 and 0.1.0-27 installations**. Use it only once the release and all signed assets are available. Source builds have their own signing keys. Keep those systems on their own repositories.

The initial package set contains `nautical-handbook`, `nautical-keyring` and `nautical-recovery`. The baseline matches the versions on build 27, so an initial refresh can report zero Nautical upgrades. The feed leaves the browser, desktop, model runtime and other components on their existing update paths. It adds no scheduled job and downloads no models.

The previous [build 24 channel](https://github.com/hishmish-md/Nautical-Linux/releases/tag/pacman-x86_64) stays separate. On build 24, enabling Polaris migrates only the original managed repository block after checking the new indexes. This updates the three listed packages. A complete build 27 system requires separate installation.

## Enable the channel

Use the installed, writable Btrfs system with the standard Arch and Nautical repository configuration. Back up your files first. Check the public key fingerprint against your trusted installation record.

```text
6B8C 60CC 7160 0566 19ED  750C E2E1 1BBA D762 4097
```

Review [the setup helper](nautical-online.py). The following Bash commands download the helper and its detached signature into a fresh folder. They check the installed public key, verify the helper and check both signed repository indexes. A failed check stops setup.

```bash
(
  set -euo pipefail
  base=https://github.com/hishmish-md/Nautical-Linux/releases/download/pacman-polaris-x86_64
  key=/usr/share/pacman/keyrings/nautical.gpg
  printf '%s  %s\n' f946f4cabac913d953c7737c3cab058158ff5dec381903344479e561cb81550e "$key" | sha256sum -c -
  setup=$(mktemp -d)
  cd "$setup"
  for file in nautical-online.py nautical-online.py.sig; do
    curl -q --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
      --max-time 45 --max-filesize 65536 -o "$file" "$base/$file"
  done
  gpgv --keyring "$key" --weak-digest SHA1 nautical-online.py.sig nautical-online.py
  printf '%s  %s\n' 280c6cae1a452be4c748e562d03d837a7aaf61b87199d8e9b484a5cbb7364b37 nautical-online.py | sha256sum -c -
  sudo /usr/bin/python -I nautical-online.py enable
  /usr/bin/python -I nautical-online.py status
)
```

After setup succeeds, review and complete a full upgrade.

```bash
sudo pacman -Syu
pacman -Sl nautical-online
```

The helper places `[nautical-online]` after Arch's `core` and `extra` and before the signed local `[nautical]` repository. Both indexes and packages require trusted signatures. The original `/etc/pacman.d/nautical.conf` stays intact. With the channel enabled, a full refresh needs GitHub access. Pacman continues to use the system trust database.

## Disable the channel

The verified helper's `disable` action works offline. You can also run `sudoedit /etc/pacman.conf` and remove only the block between these two markers, including the marker lines.

```ini
# BEGIN Nautical online updates
[nautical-online]
SigLevel = Required TrustedOnly
Server = https://github.com/hishmish-md/Nautical-Linux/releases/download/pacman-polaris-x86_64
# END Nautical online updates
```

Keep the existing `Include = /etc/pacman.d/nautical.conf` line. Run `pacman-conf --repo-list` to confirm that `nautical` remains. Disabling the channel leaves installed versions in place. Use `sudo pacman -Syu` when the network is available. If signature verification fails, keep signature checks enabled and wait for the feed to be repaired.

## Maintainers

Use Arch Linux with Bash, Python 3.14 or newer with Zstandard support, curl, GnuPG, pacman, libarchive and bubblewrap. Run tests on a disposable builder. Keep packages, private keys and working directories outside the source checkout. Use LF line endings. The release procedure pins package bytes, the public keyring and the reviewed setup helper. Fresh database timestamps and OpenPGP signatures can differ across runs.

From the repository root, set the following shell variables.

| Variable | Value |
|---|---|
| `PACKAGES` | Absolute path to the signed installed-only package set, normally `/usr/share/nautical/repo` in the staged desktop root |
| `KEYS` | Directory with the matching `nautical.gpg`, `nautical-trusted` and `nautical-revoked` files |
| `OUT` | A new staging directory with an existing parent |
| `SOURCES` | Separate directory containing the matching signed source archive and its detached signature |
| `REVIEWED` | Absolute path to a three-line SHA-256 manifest from the reviewed build 27 ISO payload |
| `ROOTFS` | Staged build 27 root with local pacman database and installed-only cache |
| `PACMAN_CONF` | Staged desktop `etc/pacman.conf` with the original `pacman.d` directory beside it |
| `SYNC` | Staged desktop `var/lib/pacman/sync` directory containing matching Arch indexes |

Use the installed-only package set extracted from the verified build 27 image. Compare it with the builder output and review all three packages before approving the manifest. Set `GNUPGHOME` only for the signing command. The script creates both indexes with [repo-add](https://man.archlinux.org/man/repo-add.8.en), embeds the existing package signatures, signs the helper and checksum manifest, then verifies each output. It performs no upload.

```bash
(cd "$PACKAGES" && sha256sum nautical-{handbook,keyring,recovery}-0.1.0-27-x86_64.pkg.tar.zst) > "$REVIEWED"
GNUPGHOME=/secure/release-keyring bash updates/stage-feed.sh "$PACKAGES" "$KEYS/nautical.gpg" "$OUT" "$REVIEWED"
python -IB updates/verify-published.py --local "$OUT" --keyring "$KEYS/nautical.gpg"
python -IB updates/verify-source.py --local "$SOURCES" --packages "$OUT" --keyring "$KEYS/nautical.gpg"
```

Run the following tests as root in a disposable Arch builder without access to the signing key. The first uses copied configuration files and local responses. The second creates a fresh test keyring, simulates older installed versions, verifies downloads over loopback, rejects altered data and performs a package transaction in a temporary root. It checks that the same client accepts the complete installed-only index during a future expansion.

```bash
python -IB updates/verify-client.py "$OUT" "$PACMAN_CONF" "$KEYS/nautical.gpg"
python -IB updates/verify-feed.py "$OUT" "$ROOTFS" "$SYNC" "$KEYS"
```

### Corresponding source

The two source assets are `nautical-online-0.1.0-27-source.tar.gz` and its detached `.sig` file. Preserve these separately from the 14-file pacman staging directory. The archive includes the three original PKGBUILDs, text sources, the ASCII-armored public key and rebuild instructions. It reflects the handbook and NVIDIA documentation shipped in build 27. Later source snapshots may describe different desktop defaults.

The independent source test compares all three recipe digests against the signed packages, checks all payload files and permissions and verifies the armored key against the local trust anchor. An extracted source archive is sufficient for local package builds.

### Initial release

Complete source, notices and distribution review before publishing. Each package must include the Apache-2.0 license and project notice. Include a link to the signed matching source in the release notes.

1. Confirm the [GitHub release policy](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases). A fixed update URL requires replaceable indexes. For immutable releases, use a new tag and a separately reviewed client migration for each revision.
2. Set `COMMIT` to the reviewed public commit and `NOTES` to the approved release notes file. Run the [GitHub CLI](https://cli.github.com/manual/gh_release_create) command below to create a draft.
3. Verify the release contains 16 assets, comprising 14 feed files and the two source files. Check that the installer media release remains separate. Publish this draft as a prerelease when approved.
4. Run both anonymous download tests. The feed check covers seven OpenPGP signatures, all 12 manifest hashes, the exact package bytes and the records in both indexes. The source check independently authenticates the source archive and compares it to the published packages. Run a full upgrade in a disposable test installation before announcing availability.

```bash
gh release create pacman-polaris-x86_64 "$OUT"/* "$SOURCES"/* \
  --repo hishmish-md/Nautical-Linux --target "$COMMIT" --draft --prerelease \
  --title "Nautical package updates · x86_64" --notes-file "$NOTES"
```

```bash
python -IB updates/verify-published.py --github --keyring "$KEYS/nautical.gpg"
python -IB updates/verify-source.py --github --keyring "$KEYS/nautical.gpg"
```

### Later releases

Review every added package, source archive, license and dependency together. Raise the integer package release for any changed package. Update the allowlist, checksums, client scope and tests in this directory. Verify the new packages against the previous set, including a full upgrade test for existing users. Keep old versioned files available for clients with cached indexes.

On a mutable channel, upload all new packages and their signatures before replacing the signed indexes and manifest. GitHub asset replacement spans multiple requests. Schedule a short maintenance window, keep a verified copy of the prior metadata and expect refreshes to fail closed during the switch. Repeat the anonymous test and a full upgrade. If the release has to be withdrawn, restore matching signed indexes and publish a corrected higher version for systems that already upgraded.

Review the [pacman configuration reference](https://man.archlinux.org/man/pacman.conf.5.en) for repository precedence and signature policy.
