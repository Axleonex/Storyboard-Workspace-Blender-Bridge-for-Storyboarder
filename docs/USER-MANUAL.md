# Storyboard Workspace user manual

For add-on version **0.5.17** in Blender and Bforartists.

- [Install and open the Desk](#install-and-open-the-desk)
- [Select, time, and arrange boards](#select-time-and-arrange-boards)
- [Draw and erase](#draw-and-erase)
- [Review playback](#review-playback)
- [Save and exchange projects](#save-and-exchange-projects)
- [Move or rotate the whole storyboard](#move-or-rotate-the-whole-storyboard)
- [Place board images and trace them](#place-board-images-and-trace-them)
- [Use boards while animating](#use-boards-while-animating)
- [Capture a camera into a board](#capture-a-camera-into-a-board)
- [Troubleshooting](#troubleshooting)

## Install and open the Desk

Get the ZIP that matches your Blender version from [GitHub Releases](https://github.com/Axleonex/Storyboard-Workspace-Blender-Bridge-for-Storyboarder/releases) or [build it from source](../README.md#build-from-source).

| Host version | Installer | Where to install |
| --- | --- | --- |
| Blender 4.2 through 5.x | Extension ZIP | **Edit → Preferences → Get Extensions → menu → Install from Disk** |
| Blender 4.0 or 4.1 | Legacy add-on ZIP | **Edit → Preferences → Add-ons → Install** |

1. Select the ZIP in the installer and enable **Storyboard Workspace** if prompted.
2. Hover over a 3D viewport and press **N**. Open the **Storyboard** sidebar tab.
3. Choose **New Storyboard** to start with one blank board. Choose **Import Storyboarder Scene** to open an existing `.storyboarder` project.
4. In the **Storyboarder Desk** workspace, select **Draw** and make a stroke. Use **Desk → Saving → Save .blend** to save your working project.

Generate a practice project with [the demo script](../README.md#generate-a-practice-project). Import its `demo.storyboarder` file with the adjacent `images/` folder.

### Find your way around

| Location | Use |
| --- | --- |
| **Storyboarder Desk** workspace tab | Draw in the main viewport and select boards in the filmstrip below it. |
| **N → Desk** in the Desk viewport | Edit board details, select drawing tools, use references, and save. |
| **N → Storyboard** in the main viewport | Open the board list, select boards, draw, save, or reopen the Desk. |
| **Storyboard Playback** workspace tab | Review the board sequence with imported audio in the Video Sequencer. |

To return to the Desk, click the **Storyboarder Desk** tab. If the tab is missing, click **Reopen Storyboard Deck** under **Save Storyboard .blend** in the **Storyboard** sidebar. The button also switches to an existing Desk tab. **F3 → Open Storyboard Desk** is another way to open it.

When you reopen a saved `.blend`, select the storyboard scene before opening the Desk if another scene is active.

## Select, time, and arrange boards

### Timeline and Cards

In the 3D Viewport, press **N** and open **Storyboard → Timeline Cards Display**. Choose either switch, both or neither. Save the `.blend` to remember the choice for this storyboard.

- **Desk** is on by default. It shows the filmstrip in Storyboarder Desk.
- **Standard** is off by default. Turn it on to show thumbnails at their actual frame ranges in the regular Timeline, including in linked 3D scenes. You can still scrub, pan and zoom as usual.

The **Boards** checkbox in each Timeline header controls the corresponding switch. If only the header is visible, drag the Timeline’s top edge up to make room. Use **Refresh Thumbnails** if the pictures are missing or outdated. Hiding the strip leaves playback and board selection settings unchanged.

On the Desk, use the filmstrip header menu to switch between **Timeline** and **Cards**.

- **Timeline** shows each card at its position and duration. Scrub the playhead to select and display the board at that frame. Outside the board ranges, the last selected board stays visible.
- **Cards** shows equal-width thumbnails. Click a card to select it. Use the mouse wheel over the cards or the header arrows to page through the set.
- **Fit Boards** frames the entire sequence in the Timeline. The filmstrip’s refresh button and **Desk → Refresh Thumbnails** render new previews from your artwork.

Turn on **Desk → Settings → Disable Automatic Timeline Board Display** to move the playhead while keeping the selected card, drawing and sidebar on the same board. Uncheck it to follow the playhead again immediately. Playback still previews each shot and selects the current board when paused. Save the `.blend` to keep this setting for the scene.

### Board panel

Open **Desk → Board** to edit the selected board.

| Control | Result |
| --- | --- |
| Arrows beside **Board X of Y** | Select the previous or next board and seek to its start frame. |
| **Name**, **Notes**, **Dialogue** | Playback shows the latest text for each board, including pending edits. Click **Apply Text Edits** to keep manual changes. |
| **Auto-Apply Text Edits** | Turn it on to apply pending text on the current board and update all three fields as you type. It starts off. Save the `.blend` to keep your changes and this setting. Use **Save to Folder** separately to update Storyboarder. |
| **Seconds** and **Frames** | Edit either duration field. The other field and Timeline exposure update immediately. |
| **Add board** | Create and select a blank board. |
| **Duplicate** | Create a board with its own drawing and raster images. |
| **Move Back** and **Move Forward** | Move the selected board one slot toward the start or end. The playhead follows it to its new start frame. |
| **Add Grease Pencil** | Appears when the board has no drawing. Add a blank drawing without changing the board, timing, text or imported images. |
| **Delete entire board** | Confirm removal of the board, including its timing, text and artwork. Blender keeps at least one board in the scene. |

The **Storyboard** sidebar also offers **Previous**, **Next**, **Add**, **Duplicate**, **Delete Entire Board**, **Move Back**, **Move Forward**, and **Board Details**. Use **Ctrl+Z** for Blender edits such as deleting a board. For a deletion already sent to Storyboarder, use the [folder recovery steps](#recover-a-board-after-folder-sync).

### Set a length from the Timeline

1. Move the playhead to the board you want to resize.
2. Click the clock icon next to **Fit Boards**. Its tooltip says **Board Length**.
3. Drag the **Frames** slider or type a frame count. The Timeline updates as you edit.

**Board Length** edits the selected board when automatic Timeline display is disabled or the playhead is outside every board range. Check the board name in the popup before changing its length.

Board durations use seconds and the scene frame rate. For example, two seconds at 24 fps spans 48 frames. A board with zero frames stays in **Cards** and the **Board** panel. Give it a positive duration to show it in the Timeline. Very short boards can round down to zero frames.

## Draw and erase

1. Select the board you want to draw on.
2. Click **Desk → Drawing tools → Draw**. In the **Storyboard** sidebar, use **Draw on Active Board**.
3. Draw with Blender’s native Grease Pencil brush. Click **Erase** to use the native eraser.
4. Click **Refresh Thumbnails** when you want the filmstrip to show your latest drawing.

Deleting the Grease Pencil object leaves the board in place. Return to the board and click **Draw** to start a fresh sketch. **Add Grease Pencil** in the Board panel creates a blank drawing without switching tools.

Pause playback before drawing. **Draw** and **Erase** select the drawing under the playhead without moving the Timeline. In **Cards** or with automatic Timeline display disabled, they use the board you selected manually.

If you clicked another object, use **Desk → Drawing tools → Select Active Board** to reselect the drawing without switching brushes. If Auto Keying is on, turn it off before editing away from frame 1 to avoid creating a separate drawing frame.

| Control | Use |
| --- | --- |
| **Size** and **Strength** | Set the active brush size and strength where the drawing controls expose them. |
| Pen pressure icons | Toggle pressure for size or strength on brushes that support those settings. |
| **Ink** | Change the active material’s ink color when the field is available. |
| **Fit** | Restore the camera-aligned view of the board. |
| **Show guides** | Toggle Blender viewport overlays in the drawing viewport. |

Use Blender’s brush shelf to select brushes. Imported images and camera captures sit behind the board’s Grease Pencil drawing. The `.blend` retains editable ink. Storyboarder receives rendered artwork.

## Review playback

| What to review | Where to play |
| --- | --- |
| Board cuts and timing on the drawing canvas | Press **Play** in the Desk Timeline. Pausing immediately selects the card under the playhead and shows its details in the sidebar. **Disable Automatic Timeline Board Display** affects scrubbing only. Press **Play** again to resume from that frame. |
| The sequence with imported audio | Click **Playback** in the Desk or **Build Playback** in the **Storyboard** sidebar. |

During Desk Timeline playback, **Notes** and **Dialogue** stay visible and follow the board on screen, including unapplied edits. Pause to edit the text.

**Build Playback** renders board images and adds imported audio in the **Storyboard Playback** tab. Hover over the Sequencer and press **Space**. Audio starts with its board and can continue over the next cut.

Click your drawing workspace tab or **Return to Boards** in the Sequencer header to go back. Rebuild after changing artwork or timing. The command updates the same playback tab.

Edits to preview strips stay in the preview. Use the **Board** panel to change the storyboard’s actual timing or order. If the preview media is missing after reopening Blender, run **Build Playback** again.

## Save and exchange projects

| Goal | Command | Result |
| --- | --- | --- |
| Keep editable work | **Save .blend** | Saves editable strokes, board data, and packed media. |
| Update one board | **Save Board to Storyboarder** | Saves artwork as a Fill layer plus current Notes and Dialogue. |
| Update the original project | **Save to Folder** | Publishes board order, durations, applied text edits, and artwork. |
| Share a separate copy | **Export Storyboarder Copy** | Writes a new `.storyboarder` project and its media. |

Find **Save .blend** and **Save to Folder** under **Desk → Saving**. Find the other two commands under **Desk → Import / capture / export**.

### Bring a project into Blender

1. Keep the `.storyboarder` file beside its `images/` folder and any linked media.
2. Choose **Import Storyboarder Scene** and select the `.storyboarder` file.
3. Review any import warnings in the **Storyboard** sidebar. Save a `.blend` for your editable work.

The import brings in board order, timing, notes, dialogue, supported raster artwork, and available audio. The add-on uses the supplied composite when the project has one.

### Send edits to the original Storyboarder folder

1. Save and close the project in Storyboarder.
2. For a full folder save, apply any pending text edits in Blender.
3. Pick **Save Board to Storyboarder** for one board or **Save to Folder** for the whole project.
4. Confirm the target project and wait for the save status.
5. Reopen the original `.storyboarder` file in Storyboarder to see the edits.

**Save Board to Storyboarder** finds the selected board by its original ID, even after a reorder. It saves artwork and applies the current Notes and Dialogue for this board, even with Auto-Apply off. It preserves timing, shot labels, audio and other boards. It backs up the project file and retains the earlier artwork files.

If both apps edited the same text field, choose **Blender** or **Storyboarder** for that field. The chosen text appears in both apps. Text edited only in Storyboarder comes back into the Desk automatically. Choosing **Storyboarder** for changed artwork preserves the external image and leaves your Blender drawing intact. Subsequent saves ask again until you publish the Blender artwork or reimport. Save a separate `.blend` before reimporting to keep your editable work.

**Save to Folder** works on local Windows drives with Recycle Bin support. It adds new boards, keeps unchanged artwork, and renders changed artwork into a Fill layer. **Enable Folder Autosave** uses the same rules after about seven seconds without edits. Close Storyboarder while it runs. Use **Pause Folder Autosave** before editing in Storyboarder. Enable it again after reopening the `.blend` if you want it active.

> **Folder sync carries over deletions.** The next folder save removes deleted boards from the original Storyboarder project. Use one `.storyboarder` file per folder for this workflow.

### Bring later Storyboarder edits back into Blender

1. Save the project in Storyboarder and close it.
2. Save a `.blend` for any Blender drawing you want to keep.
3. Run **Import Storyboarder Scene** on the updated `.storyboarder` file.

The import creates a new storyboard scene. Use that scene to continue the file exchange. Full-folder saves still require a matching project. Saving one board does not import unrelated changes into Blender.

### Export a separate Storyboarder copy

1. Choose **Export Storyboarder Copy** in the Desk.
2. Choose the folder where you want the copy. An existing folder is fine.
3. Review the export options. Check **Flatten artwork and omit unsupported source data** if you accept one combined image per board in the copy. Your original stays intact.
4. Export, then click **Open Folder** in the confirmation or under **Last export** in the Desk. Open the `.storyboarder` file in Storyboarder.

For a project called *My Film*, the first copy goes into `My Film-Export/My Film-Export.storyboarder`. The next copy goes into `My Film-Export-2/My Film-Export-2.storyboarder`. Each export keeps the earlier copies.

Before rendering, the exporter checks the destination and audio files. It copies WAV, MP3, OGG, FLAC and MP4 audio unchanged. Playback depends on the codecs your Storyboarder installation supports.

The folder contains the project, its `images/` and audio, a numbered PNG `sequence/`, and `manifest.json`. Keep the folder together when moving or sharing it. The manifest records the Blender board names. Storyboarder generates its own shot labels.

Export combines native ink and raster artwork into board images. Keep the `.blend` for editable Grease Pencil strokes. For linked artwork or Shot Generator boards, use a separate copy when in-place artwork saves are unavailable. That copy carries the rendered artwork. Editable Shot Generator data stays in the original Storyboarder project.

### Recover a board after folder sync

1. Pause folder autosave and close Storyboarder.
2. Use **Open recovery backup** or **Open recovery backups** in **Desk → Saving**.
3. Make a separate copy of the current Storyboarder folder.
4. In that copy, replace the `.storyboarder` file with the backup manifest.
5. Copy missing items from the backup `images/` folder into the recovery copy’s `images/` folder.
6. Open the recovery copy in Storyboarder and verify the board and its media.

The backup folder is `.storyboard-workspace-backups` under the source project folder. Folder sync sends a copy of the previous manifest to the Windows Recycle Bin. It also recycles media used only by deleted boards. You can restore those media files to their original paths.

## Move or rotate the whole storyboard

In any 3D Viewport, press **N** and open **Storyboard → Storyboard Transform**. If your scene has no storyboard, choose one under **Control a storyboard here**. Check the scene name above the controls. You can work in the regular viewport or a linked 3D scene without opening the Desk.

1. Pause playback. Choose **Stand Upright (90°)** to face front, **Face Right** to face sideways or **Lay Flat** to face up.
2. For custom placement, use **Move, Rotate and Scale**. The position, rotation and uniform scale fields also appear after you choose an angle.
3. In the original scene, use **Inspect in 3D** to see the result outside the camera. Choose **View Through Camera** to resume drawing. The camera moves with the boards and adjusts its framing when you scale them.
4. **Reset Transform** restores the original position, orientation and scale. Save your `.blend` to keep the change.

This moves all editable boards, including hidden drawings, image layers, new boards and duplicates. A custom parent, constraint or animation on an original may prevent the group from moving. Check the reported object before trying again.

## Place board images and trace them

Under **Storyboard → 3D Scene References**, choose a destination scene or leave the field blank to create one. **Add Board Image** places a still copy of the current board. **Add All Board Images** places all copies in a row. In a linked scene, these buttons add copies there. **Opacity** and **Reference Scale** adjust the images.

### Match the originals and copies

- **Already rotated a copy?** Select that image and choose **Storyboard Transform → Match 3D Rotation**. This copies its angle to the originals once. You can also choose the reference explicitly in the image picker.
- **Want the row to follow the originals?** In the 3D scene select one image in the row, then choose **3D Scene References → Match Storyboard Transform**. The first image moves to the storyboard origin and the rest keep their spacing relative to it. Future changes to position, rotation and scale move the row and its traces together. The images remain snapshots.
- **Unlink Board Images** keeps the current placement and stops following. Unlink before copying a changed angle back to the originals.

### Choose where to draw

In the original scene, choose **Storyboard → Drawing & Layers → Draw on Trace Layer**. Use **Ink** to return to your original drawing and **Trace** to keep tracing. Additional or renamed layers appear in the layer picker.

For an independent drawing in a 3D scene, select a board image and choose **Drawing & Layers → Trace in 3D Scene**. From the original scene this command creates a new copy first. **Back to Desk** returns to the storyboard. The separate tracing stays in the 3D scene.

## Use boards while animating

1. Open **3D Viewport → N → Storyboard → Reference While Animating**.
2. Select the Blender scene where you animate. If your motion is in an FBX, import it into that scene first.
3. Click **Set Camera Background** or **Set Viewport Overlay**.
4. Scrub or play the animation scene’s Timeline to display the board at each cut.

**Set Camera Background** displays boards behind scene objects in camera view. Use an active, local camera object and camera data used only by that camera. **Set Viewport Overlay** displays the board over the viewport while you work or orbit. Both modes stay out of the final render.

In the animation scene’s **N → Storyboard → Storyboard Reference** panel, use these controls.

| Control | Use |
| --- | --- |
| **Storyboard** | Choose the source scene that contains your boards. |
| **Display** | Switch between Camera Background and Viewport Overlay. |
| **Refresh Reference Images** | Rebuild the snapshots after editing a board or changing the animation scene’s frame rate. |
| **Enable References** or **Disable References** | Show or hide the timed references. |
| **Start Frame** | Set where the first board starts in the animation scene. |
| **Set Timeline Range to Boards** | Fit the animation scene’s playback range to the storyboard. |
| **Opacity**, **Scale**, **Offset** | Adjust the visibility, size, and position of the reference. |
| **Timeline Thumbnails** | Show or hide reference cards over the animation Timeline. |
| **Show Camera View** | Switch the viewport to camera view in Camera Background mode. |

The active reference follows the animation scene’s frame rate and the board durations. It disappears outside the board range. Save the `.blend` to retain the packed reference images and settings.

## Capture a camera into a board

1. Set up a separate Blender staging scene and camera. Move that scene to the frame you want to capture.
2. Select the storyboard board that should receive the image.
3. Open **Desk → Import / capture / export** and choose the **Staging Scene** and **Staging Camera**.
4. Click **Capture camera**. In the **Storyboard** sidebar, the same action is **Capture Staging Camera**.

The capture renders a still frame as the board’s reference image. The board retains its separate Grease Pencil ink. Capture again after changing the staging scene to update the still.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| The Desk tab is gone | Select your storyboard scene. Use **N → Storyboard → Reopen Storyboard Deck** or **F3 → Open Storyboard Desk**. |
| The board has an orange outline and the pen draws nothing | Stop playback. Click **Draw** to enter Grease Pencil Draw Mode on the selected board. |
| Scrubbing leaves the same board visible | Uncheck **Desk → Settings → Disable Automatic Timeline Board Display** and drag the ruler to a different board. |
| A board is missing from the Timeline | Find it in **Cards** and give it a positive duration. Use **Fit Boards** if the exposure is outside the visible range. |
| The filmstrip shows old artwork | Click **Refresh Thumbnails**. For the animation scene, use **Refresh Reference Images**. |
| The Board panel shows **Refresh Board Details** | Click it to load the selected board’s fields. |
| I deleted a sketch and the board has no drawing | Return to the board with the arrows, cards or Timeline. Choose **Draw** to start over or **Add Grease Pencil** to leave a blank drawing before saving or exporting. To recover the old strokes, undo the deletion or open a backup. |
| The Desk asks me to check the drawing in the Outliner | A drawing may have been renamed or unlinked. Restore its original name or scene link. The Desk blocks blank replacements when an existing drawing could belong to that board. |
| A board reports a missing image | Select it. In **N → Storyboard**, use the visible **Relink** action and select the original image or replacement. |
| I cannot find my exported project | Click **Open Folder** under **Last export** during the same session. Look for a folder ending in `-Export` or a number such as `-Export-2`. The project file has the same name as its folder plus `.storyboarder`. |
| Save or export reports missing audio | Restore the original audio in the source media folder. Reimport if needed. |
| The source file changed since import | Use **Save Board to Storyboarder** to review changes to a single board. Before a full folder sync, save a separate `.blend` and reimport the current `.storyboarder` file into a new scene. |
| Folder sync is unavailable | Import from a local Windows drive with Recycle Bin support. For a standalone project, use **Export Storyboarder Copy**. |
| Camera Background asks for a camera | Set the animation scene’s active camera. Use a local camera with single-user data or use **Set Viewport Overlay**. |
| Playback media disappears after reopening | Run **Build Playback** from the drawing workspace. |
| Blender 4.3 blocks return from a tracing scene | Save the file and restart Blender. Then reopen the `.blend`. [Compatibility notes](COMPATIBILITY.md) |

See [compatibility notes](COMPATIBILITY.md) for Windows host checks and the Blender 4.3 tracing workaround.
