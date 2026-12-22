"""Exercise Desk board recovery with native Blender tools and a two-board scene."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import storyboarder_workspace as addon
from storyboarder_workspace.desk import filmstrip, playhead, workspace
from storyboarder_workspace.drawing.adapter import PAINT_MODE, brush_kind
from storyboarder_workspace.host.workspace import assert_target, document

addon.register()
assert bpy.ops.storyboard.new() == {'FINISHED'}
context = bpy.context
scene = context.scene
desk = next(w for w in bpy.data.workspaces if w.get('sb_desk'))


def check(target, frame, tool=None):
    current = document(scene)
    assert current.active_id == target
    assert scene.sb_desk_loaded_board == f'{current.id}:{target}'
    ink = assert_target(context, scene, current)
    assert ink.select_get() and not ink.hide_get()
    assert (scene.frame_current, scene.frame_subframe) == frame
    if tool:
        assert ink.mode == PAINT_MODE
        assert brush_kind(context.tool_settings.gpencil_paint.brush) == tool
    return ink


with context.temp_override(window=context.window, screen=desk.screens[0]):
    workspace.cancel_layout_jobs()
    first = document(scene).active_id
    assert bpy.ops.storyboard.add() == {'FINISHED'}
    second = document(scene).active_id
    assert bpy.ops.storyboard.select(board_id=first) == {'FINISHED'}
    cut = filmstrip.timeline_snapshot(scene)[1][1][1]
    scene.sb_desk_notes = 'Keep this draft'
    scene.frame_set(cut + 1, subframe=.25)
    # The click can precede the pending Timeline redraw.
    context.view_layer.objects.active = None
    assert bpy.ops.storyboard.desk_tool(action='DRAW') == {'FINISHED'}
    ink = check(second, (cut + 1, .25), 'DRAW')
    assert bpy.ops.object.mode_set(mode='OBJECT') == {'FINISHED'}
    # Repair the ink object even when the document already names this board.
    ink.hide_set(True)
    context.view_layer.objects.active = scene.camera
    assert bpy.ops.storyboard.desk_tool(action='ERASE') == {'FINISHED'}
    check(second, (cut + 1, .25), 'ERASE')
    assert bpy.ops.object.mode_set(mode='OBJECT') == {'FINISHED'}
    # Return to the preceding board before letting the selection timer run.
    scene.frame_set(cut - 1)
    assert bpy.ops.storyboard.desk_select_active() == {'FINISHED'}
    first_ink = check(first, (cut - 1, 0))
    first_ink.select_set(False)
    assert bpy.ops.storyboard.desk_select_active() == {'FINISHED'}
    check(first, (cut - 1, 0))
    assert scene.sb_desk_notes == 'Keep this draft'
    assert context.object.mode == 'OBJECT'
    # Do not let a stale timer or a hidden timeline override a manual selection.
    scene.sb_desk_disable_timeline_display = True
    scene.frame_set(cut)
    assert bpy.ops.storyboard.desk_tool(action='DRAW') == {'FINISHED'}
    check(first, (cut, 0), 'DRAW')
    assert bpy.ops.object.mode_set(mode='OBJECT') == {'FINISHED'}
    scene.sb_desk_disable_timeline_display = False
    playhead.apply_pending()
    scene.sb_desk_strip_mode = 'CARDS'
    filmstrip.select_index(context, 1)
    context.view_layer.objects.active = None
    assert bpy.ops.storyboard.desk_select_active() == {'FINISHED'}
    check(second, (1, 0))
    scene.sb_desk_strip_mode = 'TIMELINE'
    scene.frame_set(cut)
    assert bpy.ops.storyboard.desk_select_active() == {'FINISHED'}
    check(second, (cut, 0))
    # Auto Key must not silently rewind, create another ink frame or be disabled.
    scene.tool_settings.use_keyframe_insert_auto = True
    try:
        bpy.ops.storyboard.desk_tool(action='DRAW')
        raise AssertionError('Auto Key should be guarded away from the ink frame')
    except RuntimeError as exc:
        assert 'Auto Keying' in str(exc)
    assert scene.tool_settings.use_keyframe_insert_auto
    assert len(check(second, (cut, 0)).data.layers.active.frames) == 1
    scene.tool_settings.use_keyframe_insert_auto = False
    playhead.started(scene)
    try:
        bpy.ops.storyboard.desk_select_active()
        raise AssertionError('Selection should be blocked during playback')
    except RuntimeError as exc:
        assert 'playback' in str(exc).lower()
    finally:
        playhead.stopped(scene)
    check(second, (cut, 0))

print('STORYBOARD_DESK_SELECTION_PASS', bpy.app.version_string)
