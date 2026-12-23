"""Source Timeline cuts and public Storyboarder writeback in a disposable scene."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import wave

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.create_demo import create_demo
import storyboarder_workspace as addon
from storyboarder_workspace.desk import filmstrip, operators, playhead, ui
from storyboarder_workspace.drawing.adapter import add_test_stroke
from storyboarder_workspace.host.workspace import assert_target, document
from storyboarder_workspace.interchange.reader import read_project
from storyboarder_workspace.playback.projection import create_preview

out = Path(sys.argv[sys.argv.index('--')+1]).resolve()
source = create_demo(out/'source')
original = json.loads(source.read_bytes())
original['boards'][0]['audio']['duration'] = 9000
with wave.open(str(source.parent/'images'/'demo.wav'), 'wb') as audio:
    audio.setparams((1, 2, 22050, 0, 'NONE', ''))
    audio.writeframes(b'\x00\x00' * 22050 * 9)
source.write_text(json.dumps(original), encoding='utf-8')
old_image = source.parent / 'images' / original['boards'][0]['url']
old_hash = hashlib.sha256(old_image.read_bytes()).hexdigest()

addon.register()
assert bpy.ops.storyboard.import_scene(filepath=str(source)) == {'FINISHED'}
scene = bpy.context.scene
project = document(scene)
first, middle, last = [board.id for board in project.boards]
assert scene.frame_end == 144
assert not scene.sb_desk_disable_timeline_display
assert scene.sb_desk_strip_mode == 'TIMELINE'
scene.sb_desk_strip_mode = 'CARDS'
assert scene.sb_desk_strip_mode == 'CARDS'
scene.sb_desk_strip_mode = 'TIMELINE'
marks = playhead.update_range(scene, project)
text = bpy.data.texts[scene['sb_document']]
legacy_payload = json.loads(text.as_string())
legacy_payload['boards'][1].update(notes=None, dialogue=None)
payload = json.dumps(legacy_payload)
text.clear()
text.write(payload)
assert scene.sb_desk_loaded_board == f'{project.id}:{first}'
bpy.app.timers.unregister(operators._details_tick)
scene.sb_desk_notes = 'Unapplied note on the first board'
scene.frame_set(37, subframe=.25)
playhead.apply_pending()
scrub = filmstrip.timeline_layout(576, 180, marks, 1, 145, scene.frame_current)
assert scrub['active_id'] == middle and document(scene).active_id == middle
assert (scene.frame_current, scene.frame_subframe) == (37, .25)
assert ui._board_position(scene, document(scene))[0] == 1
assert scene.sb_desk_name == document(scene).active.name
assert scene.sb_desk_loaded_board == f'{project.id}:{middle}'
assert (scene.sb_desk_notes, scene.sb_desk_dialogue, scene.sb_desk_duration_frames) == ('', '', 48)
assert bpy.data.texts[scene['sb_document']].as_string() == payload
assert [card['rect'][2] for card in scrub['cards']] == [144, 192, 240]


def strip_state():
    # Fixed viewport spanning frames 1..145, with the real Desk drawing code.
    region = SimpleNamespace(type='WINDOW', width=576, height=180,
                             view2d=SimpleNamespace(region_to_view=lambda x, y: (1 + x / 4, y)))
    ctx = SimpleNamespace(scene=scene, area=SimpleNamespace(regions=[region]),
                          preferences=SimpleNamespace(system=SimpleNamespace(ui_scale=1)))
    snapshot, cuts = filmstrip.timeline_snapshot(scene)
    geo = filmstrip._geometry(ctx, snapshot, cuts)
    return geo['active_id'], geo['playhead_x']


def length_target():
    popup = next(cls for cls in filmstrip.CLASSES if cls.bl_idname == 'storyboard.desk_board_length')
    props = SimpleNamespace()
    wm = SimpleNamespace(invoke_popup=lambda op: {'RUNNING_MODAL'})
    popup.invoke(props, SimpleNamespace(scene=scene, window_manager=wm), None)
    return props.board_id, props.frames


def shown_boards():
    return {obj['sb_board'] for obj in scene.objects if obj.get('sb_board') and not obj.hide_get()}


assert shown_boards() == {middle} and scene.frame_current == 37 and bpy.context.object['sb_board'] == middle
assert not playhead.playing(scene)
assert bpy.app.timers.is_registered(playhead.apply_pending)
scene.frame_set(85)
playhead.apply_pending()
assert shown_boards() == {last} and scene.frame_current == 85
assert bpy.ops.wm.save_as_mainfile(filepath=str(out/'scrubbing.blend')) == {'FINISHED'}
playhead.apply_pending()
assert shown_boards() == {last} and document(scene).active_id == last
scene.frame_set(145)
playhead.apply_pending()
assert shown_boards() == {last} and scene.frame_current == 145
scene.frame_set(1)
playhead.apply_pending()
assert scene.sb_desk_notes == 'Unapplied note on the first board'
assert document(scene).active.notes != scene.sb_desk_notes
scene.frame_set(37)
playhead.apply_pending()
scene.sb_desk_disable_timeline_display = True
playhead.apply_pending()
assert shown_boards() == {middle} and scene.frame_current == 37
scene.frame_set(85)
playhead.apply_pending()
assert shown_boards() == {middle}
assert strip_state() == (middle, 336)
assert length_target() == (middle, 48)
assert document(scene).active_id == middle
assert scene.sb_desk_loaded_board == f'{project.id}:{middle}'
assert operators.drawing_target(scene, document(scene), True).id == middle
scene.sb_desk_disable_timeline_display = False
playhead.apply_pending()
assert strip_state() == (last, 336)
assert length_target() == (last, 60)
# A drag already waiting on the timer must not change selection after the toggle.
scene.frame_set(10)
assert scene.as_pointer() in playhead.SCRUB_PENDING
scene.sb_desk_disable_timeline_display = True
assert scene.as_pointer() not in playhead.SCRUB_PENDING
playhead.apply_pending()
assert strip_state() == (last, 36)
assert document(scene).active_id == last
scene.sb_desk_disable_timeline_display = False
playhead.apply_pending()
assert document(scene).active_id == first
scene.frame_set(85)
playhead.apply_pending()
assert shown_boards() == {last}
assert bpy.ops.storyboard.select(board_id=middle, seek_timeline=True) == {'FINISHED'}
assert scene.frame_current == 37
assert scene.sb_desk_loaded_board == f'{project.id}:{middle}'
assert scene.sb_desk_duration_frames == 48
playhead.apply_pending()
assert shown_boards() == {middle} and document(scene).active_id == middle
assert bpy.ops.storyboard.select(board_id=first, seek_timeline=True) == {'FINISHED'}
assert scene.sb_desk_loaded_board == f'{project.id}:{first}'
assert scene.sb_desk_notes == 'Unapplied note on the first board'

scene.sb_desk_loaded_board = ''
assert bpy.ops.storyboard.desk_refresh_details() == {'FINISHED'}
assert scene.sb_desk_loaded_board == f'{project.id}:{first}'

scene.frame_set(1)
assert_target(bpy.context, scene, project)
assert playhead.started in bpy.app.handlers.animation_playback_pre
assert playhead.stopped in bpy.app.handlers.animation_playback_post
playhead.started(scene)
for frame, expected in [(1, first), (36, first), (37, middle), (84, middle), (85, last)]:
    scene.frame_set(frame)
    playhead.apply_pending()
    assert playhead.active(scene) == expected
    strip = filmstrip.timeline_layout(576, 180, marks, 1, 145, scene.frame_current)
    assert strip['active_id'] == expected
    assert ui._board_position(scene, document(scene))[1].id == expected
    visible = shown_boards()
    assert visible == {expected}, (frame, visible, expected)
    assert document(scene).active_id == first
# Pause inside a board, then resume without seeking to the board's start.
scene.frame_set(92, subframe=.25)
playhead.stopped(scene)
# The editable sidebar must already match before Blender runs the next timer.
assert document(scene).active_id == last
assert ui._board_position(scene, document(scene))[1].id == last
assert scene.sb_desk_loaded_board == f'{project.id}:{last}'
assert_target(bpy.context, scene, document(scene))
playhead.apply_pending()
assert (scene.frame_current, scene.frame_subframe) == (92, .25)
assert document(scene).active_id == last
assert scene.sb_desk_loaded_board == f'{project.id}:{last}'
assert_target(bpy.context, scene, document(scene))
playhead.started(scene)
assert (scene.frame_current, scene.frame_subframe) == (92, .25)
# Stop on a cut before the next preview redraw.
scene.frame_set(37)
playhead.stopped(scene)
assert document(scene).active_id == middle
playhead.apply_pending()
assert scene.frame_current == 37 and document(scene).active_id == middle
assert_target(bpy.context, scene, document(scene))
assert shown_boards() == {middle}
scene.sb_desk_disable_timeline_display = True
playhead.started(scene)
scene.frame_set(102)
playhead.apply_pending()
assert shown_boards() == {last}
assert strip_state() == (last, 404)
playhead.stopped(scene)
playhead.apply_pending()
assert scene.frame_current == 102 and document(scene).active_id == last
assert shown_boards() == {last}
assert scene.sb_desk_loaded_board == f'{project.id}:{last}'
assert_target(bpy.context, scene, document(scene))
# Disabling automatic scrubbing still leaves manual navigation alone after pause.
scene.frame_set(15)
playhead.apply_pending()
assert document(scene).active_id == last
scene.sb_desk_disable_timeline_display = False
assert bpy.ops.storyboard.select(board_id=first) == {'FINISHED'}
assert_target(bpy.context, scene, document(scene))
preview = create_preview(bpy.context, scene, project)
editor = preview.sequence_editor
strips = getattr(editor, 'strips', getattr(editor, 'sequences', None))
sounds = [strip for strip in strips if strip.type == 'SOUND']
assert len(sounds) == 1 and sounds[0].frame_final_duration == 216
assert preview.frame_end == 216
assert sorted((s.frame_final_start, s.frame_final_end) for s in strips
              if s.type == 'IMAGE') == [(1, 37), (37, 85), (85, 145)]

add_test_stroke(bpy.context.object)
assert bpy.ops.storyboard.write_source_board(confirmed=True, board_id=first) == {'FINISHED'}
amended = read_project(source)
assert amended.source['boards'][1:] == original['boards'][1:]
assert amended.active.source_uid == original['boards'][0]['uid']
assert amended.active.audio_duration_ms == 9000
assert 'blend-' in amended.active.source['url']
assert hashlib.sha256(old_image.read_bytes()).hexdigest() == old_hash
assert hashlib.sha256(Path(amended.active.layers[0].path).read_bytes()).hexdigest() != old_hash
assert document(scene).source == amended.source
assert list((source.parent/'.storyboard-workspace-backups').glob('*.storyboarder'))
scene.sb_desk_disable_timeline_display = True
scene.sb_desk_loaded_board = f'{project.id}:{middle}'
saved = str(out/'scrub-disabled.blend')
assert bpy.ops.wm.save_as_mainfile(filepath=saved) == {'FINISHED'}
assert bpy.ops.wm.open_mainfile(filepath=saved) == {'FINISHED'}
scene = bpy.context.scene
assert scene.sb_desk_disable_timeline_display
assert scene.sb_desk_loaded_board == f'{project.id}:{first}'
assert scene.sb_desk_name == document(scene).active.name
scene.frame_set(85)
playhead.apply_pending()
assert shown_boards() == {first}
assert bpy.ops.storyboard.select(board_id=middle, seek_timeline=True) == {'FINISHED'}
assert scene.sb_desk_name == document(scene).active.name

# The same board stays selected and carries its exposure to the new slot.
assert bpy.ops.storyboard.move(delta=1) == {'FINISHED'}
playhead.apply_pending()
snapshot, cuts = filmstrip.timeline_snapshot(scene)
assert cuts == ((first, 1, 37), (last, 37, 97), (middle, 97, 145))
assert scene.frame_current == 97 and snapshot.active_id == middle
assert shown_boards() == {middle}
assert ui._board_position(scene, snapshot)[0] == 2
geometry = filmstrip.timeline_layout(576, 180, cuts, 1, 145, scene.frame_current)
assert geometry['active_id'] == middle
assert [card['rect'][2] for card in geometry['cards']] == [144, 240, 192]

scene.sb_desk_disable_timeline_display = False
assert bpy.ops.storyboard.move(delta=-1) == {'FINISHED'}
playhead.apply_pending()
snapshot, cuts = filmstrip.timeline_snapshot(scene)
assert cuts == ((first, 1, 37), (middle, 37, 85), (last, 85, 145))
assert scene.frame_current == 37 and snapshot.active_id == middle
assert shown_boards() == {middle}
assert ui._board_position(scene, snapshot)[0] == 1
geometry = filmstrip.timeline_layout(576, 180, cuts, 1, 145, scene.frame_current)
assert geometry['active_id'] == middle

(out/'timeline-preview.json').write_text(json.dumps({'status':'PASS', 'blender':bpy.app.version_string,
    'desk_cuts':[1, 37, 85], 'scrub_selection':True, 'scrub_setting_persisted':True,
    'reorder_moves_playhead':True, 'pause_resume':True, 'writeback_reimport':True, 'audio_frames':216}, indent=2))
print('STORYBOARD_TIMELINE_AND_WRITEBACK_PASS', bpy.app.version_string)
