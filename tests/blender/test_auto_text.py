"""Text edits stay on the intended board across immediate Play, undo and reload."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import storyboarder_workspace as addon
from storyboarder_workspace.desk import playhead
from storyboarder_workspace.host.workspace import document

out = Path(sys.argv[sys.argv.index('--') + 1])
out.mkdir(parents=True, exist_ok=True)
addon.register()
assert bpy.ops.storyboard.new() == {'FINISHED'}
scene = bpy.context.scene
first = document(scene).active_id
assert bpy.ops.storyboard.add() == {'FINISHED'}
second = document(scene).active_id


def select(board_id):
    assert bpy.ops.storyboard.select(board_id=board_id, seek_timeline=True) == {'FINISHED'}


def preview(notes, dialogue):
    playhead.started(scene)
    playhead.apply_pending()
    assert scene.sb_desk_preview_notes == notes, (scene.sb_desk_preview_notes, notes)
    assert scene.sb_desk_preview_dialogue == dialogue
    playhead.stopped(scene)
    playhead.apply_pending()


select(first)
scene.sb_desk_notes = 'Older wording'
assert bpy.ops.storyboard.desk_apply_details() == {'FINISHED'}
assert bpy.ops.storyboard.edit(name='11A', notes='Replacement', dialogue='New line',
                               duration_ms=2000) == {'FINISHED'}
assert document(scene).active.notes == 'Replacement'
preview('Replacement', 'New line')
assert scene.sb_desk_notes == 'Replacement'
assert not scene.sb_desk_auto_apply_text
# A newer edit supersedes an older draft only in the field that changed.
scene.sb_desk_notes = 'Stale draft'
scene.sb_desk_dialogue = 'Pending dialogue'
assert bpy.ops.storyboard.edit(name='11A', notes='Updated', dialogue='New line',
                               duration_ms=2000) == {'FINISHED'}
preview('Updated', 'Pending dialogue')
scene.sb_desk_dialogue = 'New line'
scene.sb_desk_notes = 'Draft'
assert document(scene).active.notes == 'Updated'
preview('Draft', 'New line')
select(second)
scene.sb_desk_notes = 'Second draft'
select(first)
assert scene.sb_desk_notes == 'Draft'
scene.sb_desk_auto_apply_text = True
assert document(scene).active.notes == 'Draft'
scene.sb_desk_name = 'New board name'
scene.sb_desk_notes = 'Stars'
scene.sb_desk_dialogue = 'First line'
assert document(scene).active.name == 'New board name'
assert document(scene).active.notes == 'Stars'
preview('Stars', 'First line')
# Model an edit arriving just after the playback snapshot was taken.
playhead.started(scene)
playhead.apply_pending()
scene.sb_desk_notes = 'Overwritten'
assert scene.sb_desk_preview_notes == 'Overwritten'
playhead.stopped(scene)
playhead.apply_pending()
scene.sb_desk_dialogue = ''
preview('Overwritten', '')
revision = document(scene).revision
select(second)
assert scene.sb_desk_notes == 'Second draft'
assert document(scene).active.notes == ''
assert document(scene).revision == revision
scene.sb_desk_dialogue = 'Second line'
assert document(scene).active.dialogue == 'Second line'
assert document(scene).active.notes == 'Second draft'
select(first)
assert scene.sb_desk_notes == 'Overwritten'
scene.sb_desk_notes = ''
preview('', '')
assert document(scene).active.notes == ''
scene.sb_desk_notes = 'Final note'
scene.frame_set(49)
playhead.apply_pending()
assert document(scene).active_id == second
preview('Second draft', 'Second line')
assert document(scene).boards[0].notes == 'Final note'
scene.sb_desk_auto_apply_text = False
scene.sb_desk_notes = 'Manual'
assert document(scene).active.notes == 'Second draft'
assert bpy.ops.storyboard.desk_apply_details() == {'FINISHED'}
assert document(scene).active.notes == 'Manual'
scene.sb_desk_auto_apply_text = True
path = str(out / 'auto.blend')
assert bpy.ops.wm.save_as_mainfile(filepath=path) == {'FINISHED'}
assert bpy.ops.wm.open_mainfile(filepath=path) == {'FINISHED'}
scene = bpy.context.scene
assert scene.sb_desk_auto_apply_text
preview('Manual', 'Second line')
select(first)
preview('Final note', '')
print('STORYBOARD_AUTO_TEXT_PASS', bpy.app.version_string)
