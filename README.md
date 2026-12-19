# Storyboard Workspace - Blender Bridge for Storyboarder

Draw a storyboard in Blender or Bforartists, time each shot, and play the sequence with audio. Start with a blank board or import a `.storyboarder` project from Wonder Unit Storyboarder. You can send your edits back to Storyboarder or keep working in Blender.

[**Download the latest release**](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases/latest) · [Install](#install) · [User manual](docs/USER-MANUAL.md) · [Compatibility](docs/COMPATIBILITY.md)

![Blender’s Storyboarder Desk in Grease Pencil Draw Mode with a red plane crossing the mountains. The second of three boards is selected at frame 55.](docs/screenshots/storyboarder-desk.png)

*In this 24 fps sequence, the flyby lasts 2 seconds (48 frames). Edit either value in the Board panel and the other updates immediately. Scrub the Timeline to see the board at each frame.*

## Install

Download the **0.5.9** ZIP for your Blender version. Open **Edit → Preferences** and install the ZIP without extracting it.

| Blender version | Installer | Preferences |
| --- | --- | --- |
| 4.2 through 5.x | [Download extension ZIP](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases/download/v0.5.9/storyboarder_workspace-0.5.9.zip) | **Get Extensions → ▾ → Install from Disk** |
| 4.0 or 4.1 | [Download legacy ZIP](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases/download/v0.5.9/storyboarder_workspace-0.5.9-legacy.zip) | **Add-ons → Install** |

Enable **Storyboard Workspace**. In the 3D viewport, press **N** and open the **Storyboard** sidebar. Click **New Storyboard** or **Import Storyboarder Scene**. The add-on opens the **Storyboarder Desk** workspace.

## From the first board to playback

| Choose a shot in the 3D Viewport | Review the cut with audio |
| --- | --- |
| [![The Storyboard sidebar lists three shots with First light selected beside the mountain lookout.](docs/screenshots/storyboard-sidebar.png)](docs/screenshots/storyboard-sidebar.png) | [![The Storyboard Playback tab shows the final shot above three image strips and an audio strip.](docs/screenshots/storyboard-playback.png)](docs/screenshots/storyboard-playback.png) |
| Select a board in the **Storyboard** sidebar. **Reopen Storyboard Deck** takes you back to the Desk. | Click **Playback** in the Desk. Press **Space** over the Sequencer to play, then click **Return to Boards** to edit. |

In the Desk, choose **Draw** or **Erase** to use native Grease Pencil tools. Add notes and dialogue, then click **Apply Text Edits**. Use **Move Back** or **Move Forward** to reorder shots. Rebuild playback after editing the boards.

To plan a 3D shot, [use boards as references](docs/USER-MANUAL.md#place-board-images-and-trace-them), trace over them, or [show a timed overlay while animating](docs/USER-MANUAL.md#use-boards-while-animating). You can also [capture a staging camera](docs/USER-MANUAL.md#capture-a-camera-into-a-board) as the selected board’s reference image.

## Save and share

Save a `.blend` to keep editable Grease Pencil strokes. To continue in Storyboarder, export a separate project or save changes back to the imported folder. Folder sync requires a local Windows drive with Recycle Bin support.

The [exchange and recovery guide](docs/USER-MANUAL.md#save-and-exchange-projects) explains when to use **Save .blend**, **Save Board to Storyboarder**, **Save to Folder**, and **Export Storyboarder copy**. It also describes what happens to deleted boards.

## Build from source

Run the build from the repository root in PowerShell.

```powershell
python scripts/build_extension.py
```

The script writes the extension and legacy ZIPs to `dist/`. Use Python 3.11 or later.

See the [searchable manual source](docs/manual-site/README.md) to build the documentation locally.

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
