"""Delete just the ink, repair explicitly and verify the document across a reopen."""
import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.desk import playhead
from storyboarder_workspace.drawing.adapter import add_test_stroke, drawing_object, drawing_strokes
from storyboarder_workspace.host.workspace import assert_target, document
from storyboarder_workspace.persistence.save import validate_art

out = Path(sys.argv[sys.argv.index('--') + 1])
out.mkdir(parents=True, exist_ok=True)
addon.register()
assert bpy.ops.storyboard.import_scene(filepath=str(create_demo(out / 'source'))) == {'FINISHED'}
context = bpy.context
scene = context.scene
project = document(scene)
first, target, last = project.boards
add_test_stroke(context.object)
scene.frame_set(48, subframe=.25)
playhead.apply_pending()
ink = assert_target(context, scene, document(scene))
assert ink['sb_board'] == target.id
add_test_stroke(ink)
scene.sb_desk_notes = 'Stars'
scene.sb_desk_dialogue = 'Pending line'
args = dict(project_id=project.id, board_id=target.id)
before = bpy.data.texts[scene['sb_document']].as_string()


def rejected(call, message):
    try:
        call()
    except (RuntimeError, ValueError) as exc:
        assert message in str(exc), str(exc)
    else:
        raise AssertionError('Expected refusal')


def create():
    return bpy.ops.storyboard.create_blank_drawing(**args)


# A renamed drawing or one carrying another identity must never be replaced.
ink.name = 'Renamed ink'
rejected(create, 'existing')
assert len(drawing_strokes(ink)) == 1
ink.name = target.object_name
ink['sb_board'] = last.id
rejected(create, 'existing')
ink['sb_board'] = target.id
assert bpy.ops.object.delete() == {'FINISHED'}
assert not scene.objects.get(target.object_name)
rejected(lambda: bpy.ops.storyboard.desk_tool(action='DRAW'), 'Create Blank Drawing')
rejected(lambda: validate_art(scene), 'Create Blank Drawing')
assert bpy.data.texts[scene['sb_document']].as_string() == before
assert not scene.objects.get(target.object_name)

# A failed scrub can leave the previous board selected. Resolve by the playhead.
scene.frame_set(1)
playhead.apply_pending()
scene.frame_set(48, subframe=.25)
playhead.apply_pending()
assert document(scene).active_id == first.id
rejected(lambda: bpy.ops.storyboard.create_blank_drawing(
    project_id=project.id, board_id=first.id), 'target changed')
playhead.started(scene)
rejected(create, 'playback')
playhead.stopped(scene)
assert document(scene).active_id == target.id
assert scene.sb_desk_loaded_board == f'{project.id}:{target.id}'
assert scene.sb_desk_notes == 'Stars' and scene.sb_desk_dialogue == 'Pending line'
assert not scene.objects.get(target.object_name)
assert context.object is None
assert bpy.data.texts[scene['sb_document']].as_string() == before
playhead.apply_pending()
context.preferences.edit.use_global_undo = True
bpy.ops.ed.undo_push(message='Before creating a blank drawing')
assert create() == {'FINISHED'}
bpy.ops.ed.undo_push(message='After creating a blank drawing')
assert bpy.ops.ed.undo() == {'FINISHED'}
scene = context.scene
assert not scene.objects.get(target.object_name)
assert bpy.ops.ed.redo() == {'FINISHED'}
scene = context.scene
repaired = document(scene)
assert repaired.active_id == target.id
assert (scene.frame_current, scene.frame_subframe) == (48, .25)
assert (scene.sb_desk_notes, scene.sb_desk_dialogue) == ('Stars', 'Pending line')
assert len(repaired.boards) == len(project.boards)
assert repaired.boards[0] == first and repaired.boards[2] == last
target.object_name = repaired.active.object_name
assert repaired.active == target
assert len(drawing_strokes(drawing_object(scene, repaired, first))) == 1
new_ink = assert_target(context, scene, repaired)
assert not drawing_strokes(new_ink)
rejected(create, 'existing')
assert bpy.ops.storyboard.desk_tool(action='DRAW') == {'FINISHED'}
assert bpy.ops.object.mode_set(mode='OBJECT') == {'FINISHED'}
add_test_stroke(new_ink)
assert validate_art(scene)
path = str(out / 'repaired.blend')
assert bpy.ops.wm.save_as_mainfile(filepath=path) == {'FINISHED'}
assert bpy.ops.wm.open_mainfile(filepath=path) == {'FINISHED'}
scene = bpy.context.scene
assert validate_art(scene)
assert len(drawing_strokes(drawing_object(scene, document(scene), target))) == 1
# Native Save As can preserve a separate working copy before restarting.
assert bpy.ops.storyboard.select(board_id=target.id, seek_timeline=True) == {'FINISHED'}
assert bpy.ops.object.delete() == {'FINISHED'}
scene.sb_desk_notes = 'Stars'
assert bpy.ops.storyboard.desk_apply_details() == {'FINISHED'}
broken = str(out / 'incomplete-copy.blend')
assert bpy.ops.wm.save_as_mainfile(filepath=broken) == {'FINISHED'}
assert bpy.ops.wm.open_mainfile(filepath=broken) == {'FINISHED'}
scene = context.scene
assert document(scene).active.notes == 'Stars'
assert create() == {'FINISHED'}
assert validate_art(scene)
assert bpy.ops.storyboard.desk_tool(action='DRAW') == {'FINISHED'}
assert document(scene).active.notes == 'Stars'
print('STORYBOARD_INK_RECOVERY_PASS', bpy.app.version_string)
