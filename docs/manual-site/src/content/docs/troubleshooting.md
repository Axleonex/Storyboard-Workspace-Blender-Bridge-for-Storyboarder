---
title: Troubleshooting
description: Resolve common drawing, playback, reference, and file exchange problems.
---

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
| Blender 4.3 blocks return from a tracing scene | Save the file and restart Blender. Then reopen the `.blend`. |
