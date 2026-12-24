---
title: Arrange and time boards
description: Select, reorder, duplicate, delete, and retime storyboard boards.
---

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

The **Storyboard** sidebar also offers **Previous**, **Next**, **Add**, **Duplicate**, **Delete Entire Board**, **Move Back**, **Move Forward**, and **Board Details**. Use **Ctrl+Z** for Blender edits such as deleting a board. For a deletion already sent to Storyboarder, use the [folder recovery steps](/storyboarder-and-saving/#recover-a-board-after-folder-sync).

### Set a length from the Timeline

1. Move the playhead to the board you want to resize.
2. Click the clock icon next to **Fit Boards**. Its tooltip says **Board Length**.
3. Drag the **Frames** slider or type a frame count. The Timeline updates as you edit.

**Board Length** edits the selected board when automatic Timeline display is disabled or the playhead is outside every board range. Check the board name in the popup before changing its length.

Board durations use seconds and the scene frame rate. For example, two seconds at 24 fps spans 48 frames. A board with zero frames stays in **Cards** and the **Board** panel. Give it a positive duration to show it in the Timeline. Very short boards can round down to zero frames.
