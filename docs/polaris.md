# Nautical 0.1.0 · Polaris

**Desktop Early Access · x86-64 UEFI · build 27**

Polaris brings the Polaris Echo star to the login screen, desktop and Fastfetch. Switch from the Twilight starfield to the First Light sail with **Super + T**. Use **Super + Shift + S** to copy a region and save a PNG, or **Esc** to cancel.

The standard profile combines a Hyprland desktop, a second Openbox session, Waterfox, development tools and an offline handbook. It includes local diagnostics and English speech tools. Choose No model, Light 3B or Full 7B at install time. The last two choices suggest a separate download. No language model runs on first login.

## What you can download

Choose the [Desktop release](https://github.com/hishmish-md/Nautical-Linux/releases) for the desired build. Follow the download instructions on that release. A bootable release includes four numbered parts, the ISO signature and a signed manifest. Use all four parts from the same release. Never flash a single part, a package archive or GitHub's automatic source ZIP.

For a self-build, use the following guide.

Start from the [build guide](build.md) on a separate Arch builder. Use a clean checkout and record the revision, package release number, signing fingerprint and ISO checksum. Arch mirrors change over time. A locally built image has its own key and package versions.

> [!CAUTION]
> The installer erases the entire destination disk. Use a [disposable UEFI VM](try.md) without host disk passthrough first. For physical installs, use a dedicated drive and confirm its identity before committing. A snapshot does not replace a separate backup.

## What has been tested

The baseline is Desktop **0.1.0-24**. Its owner reported a full pass on a Ryzen 5 9600X and NVIDIA RTX 5060 Ti with 32 GiB of RAM, a dedicated NVMe drive and two monitors. The checklist covered installation, boot, display rotation and scaling, desktop shortcuts, both browsers, both local model profiles, audio, suspend and resume, system upgrades, Linux LTS, snapshot boot and booting other operating systems on separate drives.

The checklists describe this particular machine. They do not establish support for other graphics drivers, laptop firmware, shared-disk installs or every virtual GPU. An older VM report of a model failing to load remains unresolved. Start with `nautical-model status` and `nautical-model check` when diagnosing startup.

## Changes since the hardware baseline

- The build 27 desktop uses Waterfox and keeps the Gecko decoder sandbox enabled by default on NVIDIA. Hardware video decoding may vary. Verify practical playback and decoder activity on your system.
- The public tree omits private build history, training workspaces and legacy host launchers. It includes the Desktop build recipes, installer patches, tests and package metadata.
- The optional [signed update channel](updates.md) is separate from Arch repositories. Self-built systems should use their own trusted signing keys.

**Existing build 24 users on NVIDIA** can keep the decoder sandbox enabled by creating the following file as their regular user and rebooting before opening Firefox. The Waterfox launcher already clears the override.

```sh
config="${XDG_CONFIG_HOME:-$HOME/.config}/nautical"
mkdir -p "$config" && touch "$config/disable-nvidia-vaapi"
```

The public source changes have separate test coverage. The build 24 hardware result does not qualify a new ISO.

## First boot

Run these checks as the logged-in user.

```sh
pacman -Q nautical-identity
systemctl --failed
systemctl --user --failed
nautical diagnose --quick
nautical-hardware-check
```

See the [hardware notes](hardware.md), [model guide](../runtime/docs/CLI.md), [assistant guide](assistant-use.md) and [recovery instructions](../installer/rescue/README.md). If an update affects graphics, try the LTS boot entry before making any changes to the filesystem.
