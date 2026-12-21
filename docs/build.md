# Build Nautical on Arch Linux

The `standard` profile and `bash build/release.sh desktop` create a signed x86-64 UEFI image with the offline installer, Hyprland desktop, developer tools, local assistant and English speech recognition. The assistant runs without weights for local checks. Users can download or import a language model later.

These instructions build a new local image. Arch mirror contents, signing keys and ISO timestamps vary between builds. This process does not reproduce an earlier ISO digest. See the [project overview](../README.md) for current distribution status.

## Isolate the builder

Use a dedicated x86-64 Arch builder on a Linux filesystem with root access, loop devices, mount namespaces, OverlayFS and working DNS. Keep the Windows and Arch installations being protected out of the builder. The build imports its own public key into the builder's pacman keyring. Only the optional Complete build prepares a GPU runtime under `/opt/nautical/runtime`.

The reference build ran with six CPU cores, about 15 GiB of RAM in the builder and 4 GiB of swap. Budget at least 100 GiB of free working space for Desktop and additional room for complete media, model exports and virtual machines. Use an ordinary build account for compilers, Cargo and makepkg. Root orchestrates pacstrap, private mounts and Archiso.

Start in a clean source checkout on your disposable builder. Use a new build account with no sensitive files. The compiler synchronizes and replaces working copies under that account's `~/nautical` directory. Keep the checkout in a separate directory readable by the build user, for example `/srv/nautical-source`. Run the commands below in a root Bash shell from the checkout.

```bash
set -euo pipefail
mapfile -t deps < <(sed -e 's/#.*//' -e '/^[[:space:]]*$/d' config/packages/build-deps.txt)
pacman -Syu --needed "${deps[@]}"
useradd --create-home --shell /bin/bash shipyard
export BUILD_USER=shipyard
export NAUTICAL_WORK=/var/tmp/nautical-build
export NAUTICAL_ASSETS=/var/tmp/nautical-assets
export NAUTICAL_PKGREL=1
export NAUTICAL_PROFILE=standard
runuser -u "$BUILD_USER" -- test -r "$PWD/packaging/stage.py"
python -IB packaging/test_catalog.py
```

For subsequent runs on this builder, reuse your dedicated build account and skip the `useradd` command. The package release `1` is for an isolated local build. Increment it for every new build at the same version that will share an update channel. Keep images from different builds in separate directories because they have the same filename.

The release driver records the Git revision from a clean checkout. If you use an archive produced with `git archive --format=tar`, verify its source independently, then set `NAUTICAL_REVISION` to the full, matching 40-character commit ID. Leave it unset for a modified checkout or unknown archive. Such builds are marked `unversioned`. Keep private signing material in `$NAUTICAL_WORK/private` restricted to root.

## Select installed features

The build reads [project defaults](../config/project.toml), [profiles](../config/profiles.toml), [external package groups](../config/packages) and [component dependencies](../packaging/components.toml). Review a change before building.

```bash
python -IB packaging/catalog.py modules
python -IB packaging/catalog.py packages --profile no-assistant
python -IB packaging/catalog.py requested --profile desktop-core
python -IB packaging/catalog.py modules --omit runtime
```

| Profile | Contents |
|---|---|
| `standard` | Desktop, development tools, Host overview, speech, assistant and model runtime. Default Desktop build. |
| `no-assistant` | Development and Host overview with the assistant, UI, speech payload and model runtime omitted. Desktop image only. |
| `desktop-core` | Desktop, handbook and recovery without Workbench, Host, speech or inference. Desktop image only. |

A component that depends on an omitted component drops out alongside it. `--omit` previews that effect. Save a new named entry in `config/profiles.toml` to build a custom selection. Choose `NAUTICAL_PROFILE` before staging packages. On standard Desktop, **No model**, **Light** and **Full** all install offline on a disk of at least 35 GiB. Light and Full save a download suggestion. They do not change the package set or start inference.

## Build Desktop

```bash
bash build/release.sh desktop
```

The release driver builds a guarded Calamares package, creates a clean target template, compiles Rust components and signs project packages and the database. It composes the target through a private OverlayFS mount, then adds the payloads to the live Archiso profile. The live session and installed system have distinct accounts, configuration and software.

The first build needs network access for Arch packages, [Calamares](../installer/package/README.md), locked Cargo dependencies and checksum-pinned assets. [Bibata cursors](../build/cursors.sh), [Papirus folders](../build/papirus-folders.sh), [Whisper English](../build/voice.sh) and [Waterfox](../packaging/waterfox.py) are cached in `$NAUTICAL_ASSETS`. Keep the corresponding licenses. Cached assets are checked again before packaging.

All desktop profiles install `nautical-waterfox` as the default browser. The live image uses the standalone GTK handbook in Welcome. Neither package list includes Firefox. When updating Waterfox, verify the Linux x86_64 archive against the [upstream digest](https://www.waterfox.com/download/), update the version and SHA-512 in `packaging/waterfox.py`, the component description and the source revision in [NOTICE](../packaging/waterfox/usr/share/licenses/nautical-waterfox/NOTICE). Increment `NAUTICAL_PKGREL` and rebuild. The browser under `/opt/waterfox` is package-managed. Distribute browser fixes as fresh signed packages.

On a trusted local rebuild, `NAUTICAL_CALAMARES` can point to a previously built package from the same recipe and patches. The driver checks the package name and `dedicated-disk-v3` marker. That marker alone cannot verify the complete build. Leave the variable unset to rebuild the package. Increase `NAUTICAL_PKGREL` whenever shipping changed packages at the same version. The offline updater rejects different package bytes at an unchanged version.

## Other build modes

The build scripts also support a separate `complete` mode for operators who already maintain verified model pairs, an offline runtime and the appropriate redistribution rights. The public Desktop workflow does not require these artifacts. Keep weights, training data and optimizer state outside this checkout.

## Verify and retain

The release driver calls `qa/verify-image.sh`. This checks the detached ISO signature and SHA-256 before a private read-only mount. It verifies the EFI entry point, release details, live installer guard, local key, packages and repository signatures, then applies the installer's manifest checks to each possible payload choice. To rerun manually on the builder, use the same build environment.

```bash
for iso in "$NAUTICAL_WORK"/out/nautical-*-x86_64.iso; do
    bash qa/verify-image.sh "$iso"
done
```

For a Desktop build, retain the following files from `$NAUTICAL_WORK`.

| Source | Purpose |
| --- | --- |
| `out/nautical-0.1.0-desktop-x86_64.iso` and its `.sig` and `.sha256` siblings | Image and verification files |
| `keyring/nautical.gpg`, `nautical-builder.asc`, `signing-fingerprint.txt` | Public signing material. Copy `nautical.gpg` beside the ISO for the [verification commands](try.md#verify-the-media). Distribute the trusted fingerprint independently. |
| `payload/nautical/x86_64/packages.txt` and `profile.json` | Installed package list and profile. Keep these with the corresponding source archive and release record. |

The driver generates `verified.json` and a standalone verification helper only for a source-pinned standard `both` build. Retain the GPU lockfile for Complete media. The local build script generates a development key without a passphrase. Restrict access to the builder and keep private backups separate. Use an independently protected signing process for any release intended for other users. Never package its secret key or copy it to a release folder.

Target templates are cached by the explicit package set. For a new Arch mirror snapshot use a fresh workspace. A new workspace creates a different development key unless a trusted operator provisions the original private key first. Keep the old package set and media until recovery has been checked. See the [offline VM test](try.md), [secondary disk fixture](../qa/witness/) and [hardware checks](../qa/hardware/README.md).

After verifying a pair, you can [build a smaller update image](../tools/update-media/README.md) to transfer the signed Nautical packages alone. This image cannot boot a computer. The existing [interactive updater](../installer/updates/README.md) checks the signing key and installed profile again on the destination.
