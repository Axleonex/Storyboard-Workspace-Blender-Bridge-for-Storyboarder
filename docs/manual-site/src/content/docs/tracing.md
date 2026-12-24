---
title: Storyboard Transform, layers and 3D references
description: Place reference cards in a 3D scene and trace them with Grease Pencil.
---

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
