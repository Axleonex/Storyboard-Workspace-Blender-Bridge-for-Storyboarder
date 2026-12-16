---
title: Use boards while animating
description: Display timed boards in a separate animation scene as a camera background or viewport overlay.
---

1. Open **Desk → Scene reference / tracing → Reference While Animating**.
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
