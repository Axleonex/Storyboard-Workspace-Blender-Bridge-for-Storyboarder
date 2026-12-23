"""Single-board saves, manual drafts and conflict resolution in a disposable scene."""
import json
from pathlib import Path
import sys

import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from scripts.create_demo import create_demo
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document
from storyboarder_workspace.interchange.writeback import review
from storyboarder_workspace.drawing.adapter import add_test_stroke

addon.register()
out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
source = create_demo(out / 'source')
assert bpy.ops.storyboard.import_scene(filepath=str(source)) == {'FINISHED'}
scene = bpy.context.scene
board_id = document(scene).active_id


def save(**options):
    return bpy.ops.storyboard.write_source_board(confirmed=True, board_id=board_id, **options)


def blocked(reason, **options):
    before = source.read_bytes()
    try:
        save(**options)
    except RuntimeError as exc:
        assert reason in str(exc), str(exc)
    else:
        raise AssertionError('Expected save to be blocked')
    assert source.read_bytes() == before


scene.sb_desk_auto_apply_text = False
scene.sb_desk_notes = 'Hold here'
assert save() == {'FINISHED'}
assert json.loads(source.read_bytes())['boards'][0]['notes'] == 'Hold here'
assert document(scene).active.notes == 'Hold here'
scene.sb_desk_auto_apply_text = True
scene.sb_desk_dialogue = 'Wait!'
add_test_stroke(bpy.context.object)
raw = json.loads(source.read_bytes())
raw['boards'][1]['notes'] = 'External'
raw['boards'].reverse()
source.write_text(json.dumps(raw))
assert save() == {'FINISHED'}
after = json.loads(source.read_bytes())
assert after['boards'][:-1] == raw['boards'][:-1]
last = after['boards'][-1]
assert (last['notes'], last['dialogue']) == ('Hold here', 'Wait!')
assert 'fill' in last['layers']
last.update(notes='External edit', dialogue='Outside', layers={})
source.write_text(json.dumps(after))
scene.sb_desk_notes = 'Desk edit'
scene.sb_desk_dialogue = 'Inside'
preview = review(document(scene))
assert set(preview.conflicts) == {'artwork', 'notes', 'dialogue'}
blocked('Choose')
assert save(review_token=preview.token, artwork='STORYBOARDER',
            notes='BLENDER', dialogue='STORYBOARDER') == {'FINISHED'}
saved = json.loads(source.read_bytes())['boards'][-1]
assert saved['layers'] == {}
assert (saved['notes'], saved['dialogue']) == ('Desk edit', 'Outside')
assert (scene.sb_desk_notes, scene.sb_desk_dialogue) == ('Desk edit', 'Outside')
preview = review(document(scene))
assert preview.conflicts == ['artwork']
assert save(review_token=preview.token, artwork='BLENDER') == {'FINISHED'}
assert 'fill' in json.loads(source.read_bytes())['boards'][-1]['layers']
assert not review(document(scene)).conflicts
assert bpy.ops.wm.save_as_mainfile(filepath=str(out/'tested.blend')) == {'FINISHED'}
assert bpy.ops.wm.open_mainfile(filepath=str(out/'tested.blend')) == {'FINISHED'}
assert not review(document(bpy.context.scene)).conflicts
print('PASS board sync, text drafts, reordering, conflict choices and reopen')
