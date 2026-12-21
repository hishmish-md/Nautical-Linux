# Calamares changes in Nautical

The live installer is built from [Calamares 3.4.3](https://codeberg.org/Calamares/calamares/releases/download/v3.4.3/calamares-3.4.3.tar.gz). The [PKGBUILD](PKGBUILD) pins the source and patch digests, lists dependencies and selects installer modules. The upstream tarball has SHA-256 `144cbbf6bdcebfb21685950db4f0777218519df095f62f4aa392f28348110d18`.

Nautical modifies ten upstream C++ files through two patches.

- [Disk guard](nautical-disk-guard.patch) checks disk selection and identity before installation.
- [Partition labels](nautical-labels.patch) uses the palette text color for partition labels.

These patches retain the [GNU GPL version 3 or later](../../LICENSES/GPL-3.0-or-later.txt) terms of the affected upstream files. The upstream authors and copyright statements are in those source files. Upstream code and third-party components retain their respective terms. The packaging step also selects the system pybind11 library and checks the required module set.

See [Build Nautical](../../docs/build.md) for the Arch environment and build procedure. The [installer guide](../README.md) explains the limits of the dedicated-disk checks. A formatted, unmounted disk can still be erased.
