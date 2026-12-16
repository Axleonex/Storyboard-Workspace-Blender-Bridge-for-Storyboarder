# Storyboard Workspace - Blender Bridge for Storyboarder

Storyboard Workspace is a Blender and Bforartists add-on for drawing with Grease Pencil and exchanging boards with Wonder Unit Storyboarder.

[User manual](docs/USER-MANUAL.md) · [Compatibility](docs/COMPATIBILITY.md) · [Searchable manual source](docs/manual-site/README.md) · [GitHub Releases](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases)

## Install

Get the **0.5.9** ZIP for your Blender version from **GitHub Releases** or [build it from source](#build-from-source).

| Blender version | Installer | Preferences |
| --- | --- | --- |
| 4.2 through 5.x | `storyboarder_workspace-0.5.9.zip` | **Get Extensions → Install from Disk** |
| 4.0 or 4.1 | `storyboarder_workspace-0.5.9-legacy.zip` | **Add-ons → Install** |

Enable **Storyboard Workspace**. In the 3D viewport, press **N** and open the **Storyboard** sidebar. Click **New Storyboard** or **Import Storyboarder Scene**. The add-on opens the **Storyboarder Desk** workspace.

## What you can do

- Draw and erase with native Grease Pencil. Edit board order, timing, notes, and dialogue in Blender.
- Scrub boards on the Timeline. Review the sequence with audio in a dedicated playback tab.
- Use board images as 3D references, trace them, or display a timed overlay while animating.
- Capture a staging camera into a board. Save editable Blender work as a `.blend`.
- Export a separate Storyboarder project or save changes back to an imported project folder. The folder sync option requires a local Windows drive with Recycle Bin support.

The [exchange and recovery guide](docs/USER-MANUAL.md#save-and-exchange-projects) explains when to use **Save .blend**, **Save Board to Storyboarder**, **Save to Folder**, and **Export Storyboarder copy**. It also describes what happens to deleted boards.

## Build from source

Run the build from the repository root in PowerShell.

```powershell
python scripts/build_extension.py
```

The script writes the extension and legacy ZIPs to `dist/`. Use Python 3.11 or later.

### Generate a practice project

```powershell
python scripts/create_demo.py dist/manual-demo
```

Import `dist/manual-demo/demo.storyboarder` using **Import Storyboarder Scene**. Keep its `images/` folder beside it.

## Run the Python tests

```powershell
python -m unittest discover -s tests -p 'test_*.py'
```

The tests in `tests/blender/` run with Blender's Python interpreter. See the [compatibility notes](docs/COMPATIBILITY.md) for tested workflows and host-specific behavior.

## License

The add-on and original demo assets use [GPL-3.0-or-later](LICENSE). This is an independent project for use with Blender and Wonder Unit Storyboarder.
