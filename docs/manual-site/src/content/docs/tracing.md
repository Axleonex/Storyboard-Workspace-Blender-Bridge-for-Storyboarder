---
title: Storyboard Transform, layers and 3D references
description: Place reference cards in a 3D scene and trace them with Grease Pencil.
---

## Move or rotate the whole storyboard

Open **Desk → Storyboard Transform**. These controls move the editable boards, including hidden drawings, image layers and the Desk camera. New and duplicated boards follow the same transform. The change is saved in your `.blend`.

- **Stand Upright (90°)** turns the stack to face front. **Face Right** turns it to the side. **Lay Flat** restores its original angle without moving it.
- **Move and Rotate** exposes position and rotation fields. They also appear after you choose an angle. **Reset Transform** restores the original placement.
- **Inspect in 3D** shows the result outside the camera. Choose **Return to Camera** to resume drawing. The camera moves with the boards, so your shot looks the same through it.
- **Match 3D Rotation** copies the angle of your 3D board images once. If they face different ways, choose a specific **Board Image**. The copies keep their own positions and sizes. Moving them later leaves the Desk unchanged.

Pause playback before repositioning the Desk. If you have already parented or animated individual boards or the camera, the add-on leaves that setup intact and reports which object needs attention.

## Draw on a board or place 3D copies

Open **Desk → Layers & 3D References**. Choose **Draw on Trace Layer** to draw over the current board. The filmstrip stays open and the playhead stays in place. Click **Ink** under the trace button to return to your original drawing. Click **Trace** to continue tracing. The highlighted layer receives your strokes. For extra or renamed layers, use the **Layer** picker in the same section. **Drawing tools → Layer** also selects the active layer.

For a separate reference, choose a **3D Scene** or leave the field blank to create one. **Reference opacity** sets visibility. **Reference scale** sets size in 3D space.

| Command | Result |
| --- | --- |
| **Add Board Image** | Places a movable still image of the selected board in the scene. |
| **Add All Board Images** | Places the boards side by side as separate still images. |
| **Draw on Trace Layer** | Creates or selects the current board's Trace layer in the Desk. |
| **Trace in 3D Scene** | Switches to the destination scene and creates an independent tracing object. |

In the destination scene, move, rotate, or resize the images as Blender image empties. Select an image and click **Trace selected reference** in the Desk sidebar to trace it. Use **Back to Desk** in the header or Desk sidebar to go back to your boards. The 3D trace stays in the destination scene.
