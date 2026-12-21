<div align="center">

<img src="docs/images/echo/echo.svg" width="88" height="88" alt="Polaris Echo">

# Nautical

**An Arch-based desktop with Hyprland, an offline installer and an optional local AI assistant.**

[Download Polaris](https://github.com/hishmish-md/Nautical-Linux/releases/tag/v0.1.0-27) · [Release notes](docs/polaris.md) · [Build an ISO](docs/build.md) · [Try in a VM](docs/try.md) · [Screenshots](#screenshots) · [Updates](docs/updates.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/echo/twilight.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/echo/light.png">
  <img src="docs/images/echo/twilight.png" width="100%" alt="Nautical on Hyprland with the Polaris Echo star in Fastfetch">
</picture>

[Twilight](docs/images/echo/twilight.png) · [First Light](docs/images/echo/light.png) · <kbd>Super</kbd> + <kbd>T</kbd> to switch

</div>

## Polaris · 0.1.0 Early Access

**[Download Desktop 0.1.0-27](https://github.com/hishmish-md/Nautical-Linux/releases/tag/v0.1.0-27)** for x86-64 UEFI. The Windows PowerShell and Linux Bash instructions download all 16 parts, verify the signatures and assemble the bootable ISO. Allow 14 GiB free. GitHub's automatic source archives are not bootable.

- **Desktop** — Switch between Twilight and First Light, tile windows in Hyprland and snip a region with <kbd>Super</kbd> + <kbd>Shift</kbd> + <kbd>S</kbd>. Waterfox is the default browser. Install Firefox separately from Arch if you prefer it.
- **Local tools** — Inspect failed services, storage and memory. Search installed manuals, create a project or open the offline handbook without starting a model.
- **Optional AI** — Choose No model, Light 3B or Full 7B. Language model weights download separately. Start and stop inference yourself.
- **Recovery** — Boot Linux or Linux LTS, inspect a Btrfs snapshot or use the [rescue console](installer/rescue/README.md).

## Installation

Read the [download and verification instructions](docs/polaris.md) before using a release image. To build your own ISO, follow these steps.

1. Follow the [build guide](docs/build.md) on a dedicated x86-64 Arch builder. The first build needs Internet access and creates a local signing key.
2. Verify the resulting Desktop ISO against your builder’s key. Start with a [UEFI virtual machine](docs/try.md), Secure Boot off and a blank virtual disk of at least 35 GiB.
3. Boot the live session, check the hardware and open **Install Nautical**. The [offline installer](installer/README.md) offers Btrfs with optional LUKS2 encryption.

> [!WARNING]
> **Installation erases every partition on the selected disk.** Use an empty dedicated drive. Back up files, disconnect unrelated drives and check the target by serial number, capacity and disk ID. Shrinking an existing Windows partition does not make this installer safe for a shared drive.

## Screenshots

Captured in an offline UEFI VM running the build 24 desktop packages. Select an image to view it at full size.

| Sign in | Choose a model |
|:--:|:--:|
| ![Polaris Echo on the Hyprland login screen](docs/images/echo/login.png) | ![Welcome with Light, Full and no-model choices](docs/images/echo/welcome.png) |
| **Ask Nautical** | **Run a local check** |
| ![The assistant and its quick actions in Twilight](docs/images/echo/assistant.png) | ![Five system checks in First Light](docs/images/echo/diagnostics.png) |
| **Find an app** | **Browse with Waterfox** |
| ![The launcher showing Nautical tools](docs/images/echo/launcher.png) | ![Waterfox running on the First Light desktop](docs/images/echo/waterfox.png) |

Twilight wallpaper adapted from [ESA/Hubble image heic1215a](https://esahubble.org/images/heic1215a/) by NASA, ESA, Harald Ebeling (University of Hawaii at Manoa) & Jean-Paul Kneib (LAM) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [credits](CREDITS.md) for modifications.

## Using Nautical

<details>
<summary><strong>Model choices and downloads</strong></summary>

The desktop includes development tools, offline English speech recognition and the assistant. The ISO contains no LLM weights. Install container tools separately if you need them.

| Local AI choice | First login |
|---|---|
| No model (default) | Use diagnostics, manuals and tools immediately. |
| Light 3B | Offers the Qwen2.5 Q8_0 GGUF download from Hugging Face (3.06 GiB). Review the [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) before downloading. |
| Full 7B | Offers the Qwen2.5 Q6_K GGUF download from Hugging Face (5.82 GiB). |

The installer records your preference. You decide when to download and start a model. You can also [switch models or import your own GGUF](runtime/docs/CLI.md). Daily diagnostics are opt-in. Enabling the timer schedules background work and replaces the last saved report.

</details>

<details>
<summary><strong>First login and keyboard shortcuts</strong></summary>

Hyprland is the default, including in VMs. Press **F1** at login to use Openbox for one session. Open the [offline handbook](handbook/overlay/usr/share/nautical/handbook/desktop.html) for USB storage, display and session settings. In a VirtIO graphics VM, lock the guest and pause it from the host. Guest sleep can leave the display blank.

| Start here | Keyboard shortcut in Hyprland |
|---|---|
| Application launcher | Super + Space |
| Terminal | Super + Enter |
| Close the active window | Super + C |
| Snip a region | Super + Shift + S or Print |
| Capture the full desktop or active window | Shift + Print or Super + Print |
| Full assistant or sidebar | Super + A or Super + S |
| Floating chat | Super + Shift + Space |
| Voice input (push-to-talk) | Super + Shift + A (global) · Ctrl + Alt + V (hold in chat) |
| Quick diagnostics | Super + Shift + D |
| Desktop settings | Super + comma |
| Toggle Light and Twilight | Super + T |
| Lock session | Super + L |
| Shortcut reference | Super + / |

</details>

<details>
<summary><strong>Offline commands and assistant examples</strong></summary>

Start with the first two [assistant exercises](docs/assistant-examples.md) or run the examples below. The [owner guide](docs/assistant-use.md) explains which actions require approval.

In **Documentation → Quick reference**, search “timer”, “hard link” or “Cargo.lock”. For details about a particular installed version, use the separate manual finder. The full window, sidebar and floating chat share a Rust backend.

```sh
nautical diagnose --quick
nautical diagnose --security
nautical guide pacman-files
nautical docs discover -- "copy files"
nautical memory map
nautical ask -- "How much RAM is available right now?"
nautical ask -- "Which package owns /usr/bin/pacman?"
nautical ask -- "Why did cups.service fail?"
nautical docs search --tool pacman -- integrity
nautical prompt init
nautical-host --text
nautical-workbench create --template rust ./tide
nautical-recovery status
```

The [Rust assistant](assistant/README.md) combines a model, local documentation, measured system state and optional memory. Both the CLI and [desktop](app/README.md) work without a running model. History, saved project knowledge, microphone use and scheduled diagnostics have separate controls. You can edit the master prompt. Permissions stay in the operation registry and policy. A model answer cannot authorize a package transaction or a service restart.

Use **Diagnostics → Local security** to check selected packages, the pacman database, local file permissions and firewall managers. A named service diagnosis summarizes recent journal categories locally. Look up a command in **Documentation** before acting on model advice. [AUR recipe review](workbench/docs/AUR_REVIEW_GUIDE.md) is opt-in and lets you compare later edits with a saved copy.

</details>

## Development

[Build guide](docs/build.md) · [Profiles](config/profiles.toml) · [Package catalog](packaging/components.toml) · [Hardware checks](qa/hardware/README.md) · [Report a bug](https://github.com/hishmish-md/Nautical-Linux/issues)

Include your build, hardware, steps to reproduce and expected result. Remove personal paths, serial numbers, credentials, and private messages before attaching logs.

## Licensing

Nautical-owned code and documentation are available under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for scope and exceptions. [Credits](CREDITS.md) describe artwork and third-party software. Upstream license terms continue to apply to their respective components.

Nautical is an independent project. It is not affiliated with or endorsed by Arch Linux.
