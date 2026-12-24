# Installing AedwenOS

The two installers, and moving from another distribution. Back to the [README](../README.md).

Two installers are provided.

**Calamares (graphical).** Launched from the **Install AedwenOS** desktop icon.
Guided, partition-aware, and the intended path for most installations. It uses
AedwenOS's own pages (welcome, location, keyboard, disk, users, **Extras**,
summary) and is still being tested on more hardware; see the roadmap.

**`aedwen-install` (command-line).** A scripted installer for advanced or
unattended use. Run from a terminal in the live environment:

```sh
sudo aedwen-install /dev/sdX
```

It creates a GPT layout with a 2 GiB FAT32 EFI system partition and a Btrfs root
with subvolumes (`@`, `@home`, `@log`, `@pkg`, `@snapshots`), copies the live
system to it, and configures Limine. It needs no network (except for the nvidia
driver) and prompts before erasing the target disk. Settings come from the
environment; the defaults are:

```sh
sudo USERNAME=aedwen TARGET_HOSTNAME=aedwenos TIMEZONE=UTC \
     LOCALE=en_US.UTF-8 aedwen-install /dev/sdX
```

| Variable | What it sets |
| --- | --- |
| `LOCALE` | Language: a UTF-8 name from `/etc/locale.gen` |
| `FORMATS` | Dates, numbers and currency, if they should differ from the language |
| `KEYMAP` | Console keymap (`localectl list-keymaps`); the desktop gets the matching layout |
| `XKBLAYOUT`, `XKBVARIANT`, `XKBOPTIONS` | Desktop layout, for one without a console keymap |

The keyboard is set in the live session before the script asks for passwords, so
you type them on the layout the login screen will use. Without a keyboard
variable it keeps the live session's layout.

## Keyboard, language and Kurdish

In Calamares, the location page sets the system language and, separately, the
dates and numbers; the keyboard page sets the layout for the live session, the
login screen and the desktop. Layouts without Latin letters come with US English
as the first layout, and Alt+Shift switches. Change it later in System Settings.

| | Dates and numbers | Keyboard |
| --- | --- | --- |
| Sorani | `ckb_IQ` | Arabic (Iraq), variant "Kurdish (Iraq, Arabic-Latin)" |
| Kurmanji | `ku_TR.UTF-8` | Turkish, variant "Kurdish (Turkey, Latin Q)"; Arabic (Syria) has one too |

Leave the system language on English, unless you want the few Kurmanji texts KDE
has. With `aedwen-install`, for Sorani:

```sh
sudo FORMATS=ckb_IQ XKBLAYOUT=us,iq XKBVARIANT=,ku_ara aedwen-install /dev/sdX
```

To type Chinese, Japanese or Korean, turn on that Extra in the installer, or run
`aedwen-extras install cjk-input` later.

## Screen reader

Meta+Alt+S turns Orca on and off. Turn it on before you open the installer, which
only connects to it at the start.

### How the two installers stay consistent

Both copy the live filesystem to disk and then run the same script,
`iso/airootfs/usr/local/bin/aedwen-postinstall`: it removes the packages below
the `LIVE ONLY` line of `iso/packages.x86_64` and the live-session files, and
sets up dracut, Limine, snapshots, the firewall and services. A step that every
installed system needs belongs there, not in one of the installers.

Calamares also has an **Extras** page: optional software, one switch per item.
Bluetooth, printing, Okular, the calculator and Haruna (video and music) are on
to begin with, the rest is off. Developer tools come per language (Python,
JavaScript/TypeScript, command-line tools), editors per editor (Zed, Neovim, Helix,
Code - OSS), and the KDE apps one by one. Items that are part of the image are
removed again after the copy if left off; the rest (marked "download" on the
page) are fetched at the end of the install, which needs a network. If the
install is offline they are skipped and listed, and `aedwen-extras pending`
installs them later; `aedwen-extras list` and `aedwen-extras install <id>` do the
same for anything else. The groups are in `iso/airootfs/usr/share/aedwen/extras`.
`base-devel` is always installed, because the AUR needs it.
`aedwen-install` installs the full image set and none of the downloadable items.

## Graphics drivers

AMD and Intel cards work with the drivers on the image. For an Nvidia card, both
installers download a driver at the end, which needs a network:

| Card | Driver |
| --- | --- |
| GTX 16, RTX 20 and newer | `nvidia-open-dkms` |
| GTX 750 to GTX 10, Titan V | `nvidia-580xx-dkms` (chaotic-aur), the last one for these cards |
| Most of GTX 700 and older | nouveau, built in: the last Nvidia drivers for them work poorly with Wayland |

Offline, or if the driver doesn't build for the kernel, the system starts on
nouveau and the installer log says what to run later.

## Migrating from another distribution

An in-place upgrade from another distribution is not supported — installation
replaces the target system. To preserve user data across the switch, keep
`/home` on a separate partition (or Btrfs subvolume) and, during installation,
mount it without formatting:

- **Calamares:** in the manual partitioning screen, assign the existing
  partition to `/home` and leave _Format_ unchecked.
- **`aedwen-install`:** not yet supported by the script; back up `/home`
  separately and restore it after installation.

Note that user _configuration_ carried over from a different desktop or distro
may need cleanup; migrating documents and data is reliable, migrating dotfiles
wholesale is not.
