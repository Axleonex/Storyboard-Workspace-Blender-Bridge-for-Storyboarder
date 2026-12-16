# Storyboard Workspace compatibility

## 0.4.1 preview

- All 38 Python tests passed. Blender 4.0.2 and 5.2.2 passed the native Timeline test with duration-scaled cards.
- Live Blender 5.2.2 verified **Fit Boards**, all 19 sample card widths and positions against the native frame ruler, the card highlight during playback and scrubbing, and the **Cards** mode used for drawing selection.

## 0.4.0 preview

- The Python suite passed 36 tests. Native Timeline playback and Save Board to Storyboarder ran in Blender 4.0.2 and 5.2.2.
- Blender 4.5.9 and 5.3.0 exercised camera and viewport reference settings, a camera-free overlay, keyframed opacity, and packed references after save and reopen.
- Live Blender 5.2.2 played through the first three sample boards at their authored cut points and drew different overlay images in a perspective viewport. Storyboarder 2.1.0 reopened a separate project copy and rendered a poster frame for the board saved from Blender.

## 0.3.1 preview

The broad compatibility table below records the 0.3.1 preview.

The Windows preview passed five native checks on one patch build from each
released Blender minor series from 4.0 through 4.5 and 5.0 through 5.3 on
December 4, 2026. The matrix samples the released series at that date.
[Blender release archive](https://www.blender.org/download/releases/)

| Blender build | Install and reopen | Desk | 3D transfer and trace | Playback and export | Camera references |
| --- | --- | --- | --- | --- | --- |
| 4.0.2 | Legacy | Pass | Pass | Pass | Pass |
| 4.1.1 | Legacy | Pass | Pass | Pass | Pass |
| 4.2.23 | Extension | Pass | Pass | Pass | Pass |
| 4.3.2 | Extension | Pass | Fresh-session return | Pass | Pass |
| 4.4.3 | Extension | Pass | Pass | Pass | Pass |
| 4.5.9 | Extension | Pass | Pass | Pass | Pass |
| 5.0.1 | Extension | Pass | Pass | Pass | Pass |
| 5.1.2 | Extension | Pass | Pass | Pass | Pass |
| 5.2.2 | Extension | Pass | Pass | Pass | Pass |
| 5.3.0 | Extension | Pass | Pass | Pass | Pass |

## Install

- Blender 4.0 and 4.1 use the legacy add-on ZIP.
- Blender 4.2 onward uses the extension ZIP.

Blender 4.0 through 4.2 use the older Grease Pencil API. Keep a copy of an older
blend file when moving it to Blender 4.3 or later. A Storyboarder export
provides a cross-version handoff with flattened board images.
[Grease Pencil compatibility notes](https://developer.blender.org/docs/release_notes/4.3/grease_pencil/)

## Blender 4.3 reload workaround

Blender 4.3.2 crashed in its dependency graph when returning from a 3D reference
scene after reopening a saved transfer project in the same Blender process.
The crash reproduced in background mode and a desktop window. It could also
occur during native cleanup after a same-session reload. Save and close
Blender before reopening this kind of file in 4.3. The add-on checks for the
affected prior transfer project and blocks its **Return to Storyboard** action.
The native test checks the guard and then opens the saved file in a fresh
process, verifies packed references and trace ink, and returns to the source.

## Verification scope

All 33 Python unit tests passed. Native checks cover workspace creation,
drawing and eraser tool selection, board edits, packed artwork and audio,
3D reference transfer, independent ink, save/reopen, Timeline references,
playback and export. Separate desktop-window checks measured a ready Desk
layout and selected Draw and Erase on 4.0.2, 4.3.2, 5.2.2, and 5.3.0.
Hands-on artist, tablet, and listening acceptance remain open.

The initial matrix recorded a transient NVIDIA OpenGL failure on the 5.3.0
transfer check while other desktop tests were active. The isolated retry passed
with the same package and test. Both records are retained.


## Desktop release retest on December 5

The installed extension on Blender 5.2.2 selected the board through the
filmstrip and routed the mouse stroke to that board only. In the scripted
fresh-import run, the first Ctrl+Z left the storyboard scene. Ctrl+Z and
Ctrl+Shift+Z passed with an explicit undo checkpoint in the control run.
A hands-on check of the regular import-to-draw workflow is still open.

The full VSE mixdown contained the test tone and its following silence.
During a separate live playback test with source PNGs replacing the rendered
board snapshots, the timeline advanced and Windows reported an audio
signal from the Blender process. Human listening acceptance remains open.
Windows reported no attached pen digitizer, so tablet pressure and drawing
feel still need an artist with a pen.
