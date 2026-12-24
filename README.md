# Storyboard Workspace - Blender Bridge for Storyboarder

**Storyboard Workspace** connects Blender and Bforartists with **Storyboarder**, Wonder Unit’s free desktop app. Import a `.storyboarder` project, sketch over a board with Grease Pencil, adjust how long each shot lasts, then export the sequence back to Storyboarder.

[**Download the Blender add-on**](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases/latest) · [Installation](#install) · [User manual](docs/USER-MANUAL.md) · [Compatibility](docs/COMPATIBILITY.md)

You can also start with a blank board and work entirely in Blender. The Storyboarder desktop app is optional.

[Download Storyboarder](https://github.com/wonderunit/storyboarder/releases/latest) · [Wonder Unit’s website](https://wonderunit.com/storyboarder/) · [Storyboarder on GitHub](https://github.com/wonderunit/storyboarder)

## The same shot in both apps

| Blender with Storyboard Workspace | Wonder Unit Storyboarder |
| --- | --- |
| [![Blender shows the red plane in Grease Pencil Draw Mode with the second board selected on the Timeline.](docs/screenshots/storyboarder-desk.png)](docs/screenshots/storyboarder-desk.png) | [![Storyboarder shows the exported flyby as shot 2A, with all three boards in the filmstrip.](docs/screenshots/storyboarder-app.jpg)](docs/screenshots/storyboarder-app.jpg) |

The second board in *Mountain Mail* lasts **2 seconds at 24 fps**. After export, Storyboarder shows the same 48 frames and the pilot’s line, “I see the pass!” Click either screenshot to see the controls at full size.

## Install

**Storyboard Workspace 0.5.17 local preview** adds [Timeline Cards Display](docs/USER-MANUAL.md#timeline-and-cards) to the 3D Viewport’s **Storyboard** tab alongside [Storyboard Transform](docs/USER-MANUAL.md#move-or-rotate-the-whole-storyboard). Show cards on the Desk, the standard Timeline, both or neither. Use the supplied 0.5.17 ZIP or [build it locally](#build-from-source). The public downloads below are for 0.5.14.

Choose the ZIP for your Blender version. Open **Edit → Preferences** and install the ZIP without extracting it.

| Blender version | Installer | Preferences |
| --- | --- | --- |
| 4.2 through 5.x | [Download extension ZIP](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases/download/v0.5.14/storyboarder_workspace-0.5.14.zip) | **Get Extensions → ▾ → Install from Disk** |
| 4.0 or 4.1 | [Download legacy ZIP](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases/download/v0.5.14/storyboarder_workspace-0.5.14-legacy.zip) | **Add-ons → Install** |

Enable **Storyboard Workspace**. In the 3D Viewport, press **N** and open the **Storyboard** tab.

- **Starting from scratch?** Choose **New Storyboard** to open the Desk with a blank board.
- **Already using Storyboarder?** Save and close the project in Storyboarder. Choose **Import Storyboarder Scene** in Blender and select your `.storyboarder` file. Keep its `images/` folder beside it.

## From the first board to playback

| Choose a shot in the 3D Viewport | Review the cut with audio |
| --- | --- |
| [![The Storyboard sidebar lists three shots with First light selected beside the mountain lookout.](docs/screenshots/storyboard-sidebar.png)](docs/screenshots/storyboard-sidebar.png) | [![The Storyboard Playback tab shows the final shot above three image strips and an audio strip.](docs/screenshots/storyboard-playback.png)](docs/screenshots/storyboard-playback.png) |
| Select a board in the **Storyboard** sidebar. **Reopen Storyboard Deck** takes you back to the Desk. | Click **Playback** in the Desk. Press **Space** over the Sequencer to play, then click **Return to Boards** to edit. |

1. **Draw.** In the Desk, **Draw** and **Erase** select the drawing under the playhead. To reselect it without switching brushes, click **Drawing tools → Select Active Board**. In Cards or with automatic Timeline display disabled, these controls use your manually selected board. If you delete a Grease Pencil object, you can still return to the board. Click **Draw** to start a new sketch, or **Board → Add Grease Pencil** to add a blank drawing.
2. **Edit board text.** Under **Board**, edit the name, notes or dialogue. Click **Apply Text Edits** or enable **Auto-Apply Text Edits**. Save the `.blend` to keep your changes.
3. **Time the shot.** Change **Seconds** or **Frames** in the Board panel. Both values update together. Drag the numbered ruler above the thumbnails to scrub through the boards. To move the playhead while keeping the selected board, check **Desk → Settings → Disable Automatic Timeline Board Display**.
4. **Pause and resume.** Press **Play** in the Desk Timeline. **Notes** and **Dialogue** stay visible and follow each board, including unapplied edits. Pause to select the card at that frame and edit its details in the sidebar. Press **Play** again to continue.
5. **Review the sequence.** Use **Move Back** or **Move Forward** to reorder shots. Click **Playback** again after editing to rebuild the preview.

Open **3D Viewport → N → Storyboard → Drawing & Layers → Draw on Trace Layer** to draw on the selected board. Click **Ink** or **Trace** directly below the trace button, or use the layer picker under **Drawing tools**. Use **Trace in 3D Scene** for an independent 3D reference and **Back to Desk** to return.

Choose **Storyboard → Storyboard Transform → Stand Upright (90°)** to rotate the editable boards and camera together. In a linked scene, **Match 3D Rotation** copies a reference image’s angle to the originals once. To make the row follow the originals, select an image and use **3D Scene References → Match Storyboard Transform**. **Unlink Board Images** keeps the current placement.

To plan a 3D shot, [use boards as references](docs/USER-MANUAL.md#place-board-images-and-trace-them), trace over them, or [show a timed overlay while animating](docs/USER-MANUAL.md#use-boards-while-animating). You can also [capture a staging camera](docs/USER-MANUAL.md#capture-a-camera-into-a-board) as the selected board’s reference image.

## Bring your edits back to Storyboarder

Save a `.blend` first to keep your Grease Pencil strokes editable. Storyboarder receives the drawings as images.

- **Create a separate copy.** In the Desk, choose **Import / capture / export → Export Storyboarder Copy**. Choose an existing folder, review the flattening notice, check the box and export. Click **Open Folder** to find the new project, for example `My Film-Export/My Film-Export.storyboarder`. Exporting again creates `My Film-Export-2` and preserves the first copy.
- **Update one board.** Close the project in Storyboarder. In the Desk, choose **Import / capture / export → Save Board to Storyboarder**. This sends artwork and applies the current Notes and Dialogue, even with Auto-Apply off. For conflicts, choose the version to keep for each field. Other boards and their order are preserved.
- **Update the original project.** Close the project in Storyboarder, then choose **Saving → Save to Folder** in Blender. Reopen the project in Storyboarder to see the changes. Folder sync requires a local Windows drive with Recycle Bin support. **It also removes boards you deleted in Blender.**

Before a full folder sync, save a separate `.blend` and reimport any outside project changes. You can still save a single board after edits to other boards. See the [exchange and recovery guide](docs/USER-MANUAL.md#save-and-exchange-projects) for single-board saves, autosave, and recovering deleted boards.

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
