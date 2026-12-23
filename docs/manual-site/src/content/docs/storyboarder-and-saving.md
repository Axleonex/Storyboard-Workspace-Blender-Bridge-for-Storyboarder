---
title: Save and send to Storyboarder
description: Save an editable blend file, update the original Storyboarder project, or export a copy.
---

Use **Save .blend** for the working file you edit in Blender. Use **Save to Folder** to update the imported Storyboarder project. Use **Export Storyboarder Copy** to make a separate project.

- [Update the original Storyboarder folder](#send-edits-to-the-original-storyboarder-folder)
- [Recover a deleted board](#recover-a-board-after-folder-sync)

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
2. In Blender, apply any pending changes to each board with **Apply Text Edits**. With **Auto-Apply Text Edits** on, new edits are already applied.
3. Open **Desk → Saving → Save to Folder**. Confirm the original project and wait for **Folder saved**.
4. Reopen the original `.storyboarder` file in Storyboarder. Check the artwork, timing, or text you changed.

:::caution[Folder sync carries over deletions]
The next folder save removes deleted boards from the original Storyboarder project. Use one `.storyboarder` file per folder for this workflow.
:::

**Save Board to Storyboarder** finds the selected board by its original ID, even after a reorder. It saves artwork and applies the current Notes and Dialogue for this board, even with Auto-Apply off. It preserves timing, shot labels, audio and other boards. It backs up the project file and retains the earlier artwork files.

If both apps edited the same text field, choose **Blender** or **Storyboarder** for that field. The chosen text appears in both apps. Text edited only in Storyboarder comes back into the Desk automatically. Choosing **Storyboarder** for changed artwork preserves the external image and leaves your Blender drawing intact. Subsequent saves ask again until you publish the Blender artwork or reimport. Save a separate `.blend` before reimporting to keep your editable work.

**Save to Folder** works on local Windows drives with Recycle Bin support. It adds new boards, keeps unchanged artwork, and renders changed artwork into a Fill layer. **Enable Folder Autosave** uses the same rules after about seven seconds without edits. Close Storyboarder while it runs. Use **Pause Folder Autosave** before editing in Storyboarder. Enable it again after reopening the `.blend` if you want it active.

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
