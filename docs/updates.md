# Updating Nautical

## Choose the right update path

| Installation | How to update |
|---|---|
| Built locally from this source | Use the signing key and signed repository from your own builder. Never replace your key with a key downloaded alongside an update. |
| Official Desktop 0.1.0-24 and 0.1.0-27 | The [optional signed channel](../updates/README.md) covers the handbook, keyring and recovery tools. Check that a published package release exists before enabling it. |
| Offline or custom profile | Follow the [offline update guide](../installer/updates/README.md) with matching, verified media. |

The Nautical packages are separate from Arch packages. Once online, keep the whole system current with `sudo pacman -Syu`. A full upgrade can install a new kernel. Review the transaction, keep a separate backup and confirm that boot and snapshot recovery work before relying on an upgraded system.

The Polaris signed channel matches the packages in build 27. A build 24 user can opt into updates to the three listed packages. This does not upgrade the rest of the desktop or install models. It does not deliver Waterfox, the NVIDIA stack, desktop themes or the model runtime. Check for browser updates separately and keep the Arch browser up to date.

## If a refresh fails

Stop on a signature error. Confirm the clock, network and intended signing key. Keep signature checking enabled. If the opt-in channel is unavailable, use the documented [disable procedure](../updates/README.md) to remove only the online configuration. Keep the installed offline repository intact.

Maintainers can find the staging command, checks and publishing sequence in the [repository guide](../updates/README.md#maintainers).
