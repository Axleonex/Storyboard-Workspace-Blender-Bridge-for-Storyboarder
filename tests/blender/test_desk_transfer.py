"""Native scene snapshots stay independent from source ink and survive reopening."""
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import bpy
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document, show_board
from storyboarder_workspace.drawing.adapter import INK_OBJECT_TYPE, LEGACY_INK, PAINT_MODE, add_test_stroke, brush_kind, drawing_strokes, ink_data_blocks
from storyboarder_workspace.desk import transfer
from scripts.create_demo import create_demo

out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
addon.register()
if not hasattr(bpy.types.Scene, 'sb_desk_target'):
    transfer.register()
target = bpy.context.scene
original_objects = {o.name: o.as_pointer() for o in target.objects}
assert bpy.ops.storyboard.import_scene(filepath=str(create_demo(out / 'source'))) == {'FINISHED'}
source = bpy.context.scene
project = document(source)
add_test_stroke(bpy.context.object)
before = project.dumps()
source_ink = {b.id: source.objects[b.object_name].data.as_pointer() for b in project.boards}
source.sb_desk_target = target
collection = transfer.send(bpy.context, all_boards=False)
assert bpy.context.scene == target
cards = list(collection.objects)
assert len(cards) == 1 and cards[0].type == 'EMPTY' and cards[0].empty_display_type == 'IMAGE'
assert cards[0].data.packed_file
assert target.sb_desk_source == source
assert document(source).dumps() == before
assert all(target.objects[name].as_pointer() == ptr for name, ptr in original_objects.items())
card = cards[0]
assert card['sb_board'] == project.active_id and card['sb_role'] == 'reference'
assert abs(card.empty_display_size - 8) < .001
card.rotation_euler = (.2, .3, .1)
bpy.context.view_layer.update()
trace = transfer.trace(bpy.context)
assert trace.type == INK_OBJECT_TYPE and trace['sb_role'] == 'trace'
assert trace['sb_board'] == project.active_id
assert trace.data.as_pointer() not in source_ink.values()
trace_layer = trace.data.layers.active
assert (trace_layer.info if LEGACY_INK else trace_layer.name) == 'Trace'
assert len(drawing_strokes(trace)) == 0
assert trace.location.z > card.location.z
assert trace.parent == card
assert target.tool_settings.gpencil_stroke_placement_view3d == 'ORIGIN'
assert target.tool_settings.gpencil_sculpt.lock_axis == 'AXIS_Z'
assert brush_kind(target.tool_settings.gpencil_paint.brush) == 'DRAW'
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        rotation = area.spaces.active.region_3d.view_rotation
        assert abs(rotation.dot(card.matrix_world.to_quaternion())) > .999
add_test_stroke(trace)
assert len(drawing_strokes(trace)) == 1
assert len(drawing_strokes(source.objects[project.active.object_name])) == 1
assert document(source).dumps() == before
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.window.scene = source
show_board(bpy.context, source, document(source), project.active_id)
collection_all = transfer.send(bpy.context, all_boards=True, target=target)
assert len(collection_all.objects) == 3
assert len({o.data.as_pointer() for o in collection_all.objects}) == 3
assert all(o.data.packed_file for o in collection_all.objects)
assert document(source).dumps() == before
assert collection_all != collection
target.sb_desk_reference_opacity = .22
assert all(abs(o.color[3] - .22) < .001 for o in collection_all.objects)
target.sb_desk_reference_scale = .7
assert all(abs(o.empty_display_size - 5.6) < .001 for o in collection_all.objects)
# Invalid targets fail before scene/collection mutation and preserve the source.
bpy.context.window.scene = source
show_board(bpy.context, source, document(source), project.active_id)
counts = (len(bpy.data.scenes), len(bpy.data.collections), len(bpy.data.images))
try:
    transfer.send(bpy.context, target=source)
    raise AssertionError('Storyboard scene accepted as a target')
except ValueError:
    pass
assert bpy.context.scene == source
assert counts == (len(bpy.data.scenes), len(bpy.data.collections), len(bpy.data.images))
assert document(source).dumps() == before
# An actual render failure restores board identity and publishes no target data.
camera = source.camera
source.camera = None
try:
    transfer.send(bpy.context, target=target)
    raise AssertionError('Camera-less render did not fail')
except ValueError as exc:
    assert 'camera' in str(exc).lower()
finally:
    source.camera = camera
assert bpy.context.scene == source
assert counts == (len(bpy.data.scenes), len(bpy.data.collections), len(bpy.data.images))
assert document(source).dumps() == before
# Tool activation can fail after the trace has entered paint mode. Neither an
# internally sent card nor trace data may remain when the command fails.
from storyboarder_workspace.desk import operators as desk_operators
real_activate = desk_operators.activate_tool


def failed_activate(context, action):
    real_activate(context, action)
    raise RuntimeError('Injected native tool activation failure')


def native_data_ids():
    store = ink_data_blocks()
    return tuple({item.as_pointer() for item in collection} for collection in (
        bpy.data.scenes, bpy.data.collections, bpy.data.objects,
        bpy.data.images, bpy.data.materials, store))


for origin, destination, action in ((source, None, 'DRAW'), (source, target, 'DRAW'),
                                    (target, target, 'DRAW'), (source, None, 'ERASE'),
                                    (source, target, 'ERASE'), (target, target, 'ERASE')):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.window.scene = origin
    if origin == source:
        source.sb_desk_target = destination
        show_board(bpy.context, source, document(source), project.active_id)
    else:
        for obj in bpy.context.view_layer.objects:
            obj.select_set(False)
        trace.select_set(True)
        bpy.context.view_layer.objects.active = trace
    real_activate(bpy.context, action)
    original_brush = bpy.context.tool_settings.gpencil_paint.brush
    original_tool = bpy.context.workspace.tools.from_space_view3d_mode(PAINT_MODE, create=False).idname
    original_active = bpy.context.object
    original_mode = original_active.mode
    original_selected = {obj.as_pointer() for obj in bpy.context.selected_objects}
    # Restoration must include presentation/tool state, not only datablock counts.
    origin.frame_set(17, subframe=.25)
    origin.tool_settings.gpencil_stroke_placement_view3d = 'CURSOR'
    origin.tool_settings.gpencil_sculpt.lock_axis = 'AXIS_X'
    views_before = []
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            region = area.spaces.active.region_3d
            region.view_perspective = 'PERSP'
            region.view_location = (2, 3, 4)
            region.view_distance = 7.5
            views_before.append((region, region.view_rotation.copy()))
    target_selection = [({obj.as_pointer() for obj in layer.objects if obj.select_get(view_layer=layer)},
                         layer.objects.active) for layer in target.view_layers]
    target_frame = target.frame_current, target.frame_subframe
    target_placement = target.tool_settings.gpencil_stroke_placement_view3d
    target_axis = target.tool_settings.gpencil_sculpt.lock_axis
    target_brush = target.tool_settings.gpencil_paint.brush
    previous_target_source = target.sb_desk_source
    if origin == source:
        # An existing target's source binding belongs to the prior state too.
        target.sb_desk_source = None
    expected_target_source = target.sb_desk_source
    ids_before = native_data_ids()
    try:
        with patch.object(desk_operators, 'activate_tool', failed_activate):
            transfer.trace(bpy.context)
        raise AssertionError('Injected tool activation failure was swallowed')
    except RuntimeError as exc:
        assert 'Injected native tool activation failure' in str(exc)
    assert bpy.context.scene == origin
    assert bpy.context.object == original_active
    assert bpy.context.object.mode == original_mode
    assert bpy.context.tool_settings.gpencil_paint.brush == original_brush
    assert brush_kind(bpy.context.tool_settings.gpencil_paint.brush) == action
    assert bpy.context.workspace.tools.from_space_view3d_mode(PAINT_MODE, create=False).idname == original_tool
    assert {obj.as_pointer() for obj in bpy.context.selected_objects} == original_selected
    assert (origin.frame_current, origin.frame_subframe) == (17, .25)
    assert origin.tool_settings.gpencil_stroke_placement_view3d == 'CURSOR'
    assert origin.tool_settings.gpencil_sculpt.lock_axis == 'AXIS_X'
    for region, rotation in views_before:
        assert region.view_perspective == 'PERSP'
        assert tuple(region.view_location) == (2, 3, 4)
        assert region.view_distance == 7.5
        assert abs(region.view_rotation.dot(rotation)) > .99999
    for layer, (selected, active) in zip(target.view_layers, target_selection):
        assert {obj.as_pointer() for obj in layer.objects if obj.select_get(view_layer=layer)} == selected
        assert layer.objects.active == active
    assert (target.frame_current, target.frame_subframe) == target_frame
    assert target.tool_settings.gpencil_stroke_placement_view3d == target_placement
    assert target.tool_settings.gpencil_sculpt.lock_axis == target_axis
    assert target.tool_settings.gpencil_paint.brush == target_brush
    assert native_data_ids() == ids_before
    assert document(source).dumps() == before
    assert target.sb_desk_source == expected_target_source
    target.sb_desk_source = previous_target_source
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.window.scene = source
source.sb_desk_target = target
show_board(bpy.context, source, document(source), project.active_id)
filename = out / 'Desk-Transfer.blend'
source_name, target_name, trace_name = source.name, target.name, trace.name
bpy.ops.wm.save_as_mainfile(filepath=str(filename))
requires_fresh_session = bpy.app.version[:2] == (4, 3)
if requires_fresh_session:
    # Native 4.3 can crash even on exit after reloading this transfer file.
    # Exercise the load-pre guard here, then actually reopen in a child process.
    assert transfer._track_transfer_reload in bpy.app.handlers.load_pre
    transfer._track_transfer_reload(str(filename))
else:
    bpy.ops.wm.open_mainfile(filepath=str(filename))
source, target = bpy.data.scenes[source_name], bpy.data.scenes[target_name]
assert target.sb_desk_source == source
assert document(source).dumps() == before
assert all(o.data.packed_file for o in target.objects if o.get('sb_role') == 'reference')
assert len(drawing_strokes(target.objects[trace_name])) == 1
bpy.context.window.scene = target
if requires_fresh_session:
    try:
        bpy.ops.storyboard.desk_return()
    except RuntimeError as exc:
        assert 'fresh Blender session' in str(exc), str(exc)
    else:
        raise AssertionError('Expected a safe stop for the Blender 4.3 reload crash')
    assert bpy.context.scene == target
    fresh_check = f'''
import bpy
import sys
sys.path.insert(0, {str(ROOT)!r})
import storyboarder_workspace
from storyboarder_workspace.host.workspace import assert_target, document
from storyboarder_workspace.drawing.adapter import drawing_strokes
storyboarder_workspace.register()
target = bpy.data.scenes[{target_name!r}]
source = bpy.data.scenes[{source_name!r}]
assert target.sb_desk_source == source
assert all(o.data.packed_file for o in target.objects if o.get('sb_role') == 'reference')
assert len(drawing_strokes(target.objects[{trace_name!r}])) == 1
bpy.context.window.scene = target
assert bpy.ops.storyboard.desk_return() == {{'FINISHED'}}
assert bpy.context.scene == source
project = document(source)
assert project.dumps() == {before!r}
assert_target(bpy.context, source, project)
'''
    subprocess.run([bpy.app.binary_path, '--background', '--factory-startup',
                    '--threads', '2', '--python-exit-code', '1', str(filename),
                    '--python-expr', fresh_check], check=True, timeout=90)
    print('STORYBOARD_43_RELOAD_GUARD_PASS', flush=True)
    return_mode = 'fresh session on Blender 4.3'
else:
    assert bpy.ops.storyboard.desk_return() == {'FINISHED'}
    assert bpy.context.scene == source
    assert document(source).dumps() == before
    return_mode = 'same session'
(out / 'transfer.json').write_text(json.dumps({
    'status': 'PASS', 'blender': bpy.app.version_string,
    'active_and_all_cards': True, 'packed_reopen': True,
    'independent_trace': True, 'source_unchanged': True,
    'invalid_target_preserved': True, 'render_failure_preserved': True,
    'native_draw_brush': True, 'rotated_reference_plane': True,
    'trace_activation_rollback_three_origins': True,
    'rollback_preserves_frame_view_tool_and_target_selection': True,
    'draw_and_erase_brush_tool_rollback_three_origins': True,
    'return_to_source': return_mode, 'human_tracing': 'PENDING',
}, indent=2))
print('STORYBOARD_DESK_TRANSFER_PASS', bpy.app.version_string)
