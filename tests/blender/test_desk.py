"""Native desk behavior, separate from human tablet and visual acceptance."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import bpy
import storyboarder_workspace as addon
from storyboarder_workspace.drawing.adapter import PAINT_MODE, brush_kind
from storyboarder_workspace.host.workspace import document, assert_target
from storyboarder_workspace.desk import workspace, operators, ui
from storyboarder_workspace.desk import filmstrip
from storyboarder_workspace.capture import render as render_module
from types import SimpleNamespace

# Native area geometry from Blender's factory screens provides concrete
# side-by-side and stacked inputs without pretending headless native joins
# have completed. The live GUI separately verifies rebuilding these layouts.
texture = bpy.data.workspaces['Texture Paint'].screens[0]
side_by_side = [a for a in texture.areas if a.type in {'IMAGE_EDITOR', 'VIEW_3D'}]
assert len(side_by_side) == 2
factory = bpy.data.workspaces['Layout'].screens[0]
stacked = [a for a in factory.areas if a.type in {'DOPESHEET_EDITOR', 'VIEW_3D'}]
assert workspace._horizontal_pair(side_by_side) is None
assert workspace._horizontal_pair(stacked) is not None
# Construct an inverted, otherwise usable-sized stack from the native extent.
def area_snapshot(area, kind, ui_type=''):
    return SimpleNamespace(x=area.x, y=area.y, width=area.width,
                           height=area.height, type=kind, ui_type=ui_type)
low, high = sorted(stacked, key=lambda area: area.y)
inverted_canvas = area_snapshot(high, 'VIEW_3D')
inverted_strip = area_snapshot(low, 'DOPESHEET_EDITOR', 'TIMELINE')
inverted_canvas.y = low.y
inverted_canvas.height = high.y+high.height-low.y-193
inverted_strip.y = inverted_canvas.y+inverted_canvas.height+3
inverted_strip.height = 190
inverted = [inverted_canvas, inverted_strip]
inverted_context = SimpleNamespace(workspace={'sb_desk':True}, screen=SimpleNamespace(areas=inverted))
assert workspace._existing_split(inverted_context) is None
assert not workspace.layout_ready(inverted_context)

out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
addon.register()
if not hasattr(bpy.types.Scene, 'sb_desk_name'):
    operators.register()
    ui.register()
original_workspace = bpy.context.workspace
original_name = original_workspace.name
def original_layout(areas):
    return [(area.as_pointer(), area.type, area.ui_type, area.x, area.y)
            for area in areas]

original_areas = original_layout(bpy.context.screen.areas)
assert bpy.ops.storyboard.new() == {'FINISHED'}
assert original_workspace.name == original_name, 'Opening Desk renamed the original workspace'
assert not original_workspace.get('sb_desk'), 'Opening Desk claimed the original workspace'
# Blender 4.0 adjusts the cached rectangle by one pixel as override exits.
assert original_layout(original_workspace.screens[0].areas) == original_areas
desk = next(w for w in bpy.data.workspaces if w.get('sb_desk'))
# A saved initialization flag is not proof that the loaded screen is usable.
workspace.cancel_layout_jobs()
desk['sb_desk_layout_version'] = workspace._LAYOUT_VERSION
desk['sb_desk_sized'] = True
with bpy.context.temp_override(window=bpy.context.window, screen=desk.screens[0]):
    source_scene = bpy.context.scene
    assert not workspace.layout_ready(bpy.context)
    workspace.open_desk(bpy.context)
    assert bpy.context.window.as_pointer() in workspace._LAYOUT_JOBS, 'Invalid saved layout was trusted'
# Leaving an already activated Desk must not be undone by its pending timer.
window = bpy.context.window
# Blender 4.0 may defer the actual activation. Model a job that has already
# seen activation before checking its behavior after the artist navigates.
workspace._LAYOUT_JOBS[window.as_pointer()]['activated'] = True
before_scene = window.scene
workspace._layout_tick()
assert not workspace._LAYOUT_JOBS, 'Layout initialization fought workspace navigation'
assert window.scene == before_scene
with bpy.context.temp_override(window=window, screen=desk.screens[0]):
    window.scene = source_scene
    workspace.open_desk(bpy.context)
    workspace._LAYOUT_JOBS[window.as_pointer()]['activated'] = True
    other_scene = bpy.data.scenes.new('Layout navigation regression')
    window.scene = other_scene
    workspace._layout_tick()
    assert window.scene == other_scene, 'Layout initialization reversed scene navigation'
    assert not workspace._LAYOUT_JOBS
    # Explicit reopening authorizes the new scene, including while another
    # initialization request is still pending.
    workspace.open_desk(bpy.context)
    assert workspace._LAYOUT_JOBS[window.as_pointer()]['scene'] == other_scene.name
    window.scene = source_scene
    workspace.open_desk(bpy.context)
    assert workspace._LAYOUT_JOBS[window.as_pointer()]['scene'] == source_scene.name
    workspace.cancel_layout_jobs()
    bpy.data.scenes.remove(other_scene)
# Background mode has no UI notifier loop; use the exact owned screen for
# structural checks. Actual geometry is qualified in the live GUI.
with bpy.context.temp_override(window=bpy.context.window, screen=desk.screens[0]):
    scene = bpy.context.scene
    desk = workspace.open_desk(bpy.context)
    count = len(bpy.data.workspaces)
    assert desk.get('sb_desk') and desk.get('sb_workspace')
    assert workspace.open_desk(bpy.context) == desk
    assert len(bpy.data.workspaces) == count
    assert workspace.canvas_area(bpy.context).type == 'VIEW_3D'
    # Headless 4.0 can expose the requested screen before updating its workspace.
    # The desktop test covers the actual activation and layout timer.
    desk_screen = SimpleNamespace(workspace=desk, screen=desk.screens[0])
    assert workspace.filmstrip_area(desk_screen).type == 'DOPESHEET_EDITOR'
    assert bpy.context.object.mode == 'OBJECT'
    assert ui._drawing_brush(bpy.context) is None
    first = document(scene).active_id
    assert bpy.ops.storyboard.add() == {'FINISHED'}
    second = document(scene).active_id
    assert first != second
    assert bpy.ops.storyboard.select(board_id=first) == {'FINISHED'}
    assert assert_target(bpy.context, scene, document(scene))['sb_board'] == first
    operators.sync_details(scene)
    scene.sb_desk_name = 'Arrival revised'
    scene.sb_desk_duration = 3.25
    scene.sb_desk_notes = 'Track the traveler into the square.'
    scene.sb_desk_dialogue = 'We made it.'
    assert bpy.ops.storyboard.desk_apply_details() == {'FINISHED'}
    board = document(scene).active
    assert board.name == 'Arrival revised' and board.duration_ms == 3250
    assert board.notes == scene.sb_desk_notes and board.dialogue == scene.sb_desk_dialogue
    assert bpy.ops.storyboard.select(board_id=second) == {'FINISHED'}
    bpy.context.preferences.edit.use_global_undo = True
    bpy.ops.ed.undo_push(message='Before board deletion')
    assert bpy.ops.storyboard.desk_delete() == {'FINISHED'}
    assert len(document(bpy.context.scene).boards) == 1
    bpy.ops.ed.undo_push(message='After board deletion')
    bpy.ops.ed.undo()
    scene = bpy.context.scene
    assert [board.id for board in document(scene).boards] == [first, second]
    assert bpy.ops.storyboard.select(board_id=first) == {'FINISHED'}
    operators.sync_details(scene, force=True)
    rows = filmstrip.refresh(bpy.context)
    assert len(rows) == 2 and document(scene).active_id == first
    assert all(bpy.data.images[row['image']].packed_file for row in rows)
    assert not filmstrip.stale(scene)
    assert filmstrip.select_index(bpy.context, 1) == second
    assert assert_target(bpy.context, scene, document(scene))['sb_board'] == second
    filmstrip.select_index(bpy.context, 0)
    operators.sync_details(scene, force=True)
    scene.sb_desk_notes = 'Track the traveler into the square.'
    assert bpy.ops.storyboard.desk_apply_details() == {'FINISHED'}
    assert filmstrip.stale(scene)
    cache_before = scene[filmstrip.CACHE]
    original_render = render_module.render_scene
    calls = [0]
    def fail_second_render(*args, **kwargs):
        calls[0] += 1
        if calls[0] == 2:
            raise RuntimeError('Injected thumbnail rendering failure')
        return original_render(*args, **kwargs)
    render_module.render_scene = fail_second_render
    try:
        try:
            filmstrip.refresh(bpy.context)
            raise AssertionError('Expected thumbnail failure')
        except RuntimeError as exc:
            assert 'Injected' in str(exc)
    finally:
        render_module.render_scene = original_render
    assert scene[filmstrip.CACHE] == cache_before
    assert document(scene).active_id == first
    assert assert_target(bpy.context, scene, document(scene))['sb_board'] == first
    assert bpy.ops.storyboard.desk_fit() == {'FINISHED'}
    tool_results = {}
    for tool in ('DRAW', 'ERASE', 'DRAW'):
        result = bpy.ops.storyboard.desk_tool(action=tool)
        assert result == {'FINISHED'}, (tool, result)
        assert bpy.context.object.mode == PAINT_MODE
        assert brush_kind(bpy.context.tool_settings.gpencil_paint.brush) == tool
        tool_results[tool] = bpy.context.workspace.tools.from_space_view3d_mode(PAINT_MODE, create=False).idname
    assert 'Erase' in tool_results['ERASE'] or 'Erase' in bpy.context.tool_settings.gpencil_paint.brush.name
    assert bpy.ops.object.mode_set(mode='OBJECT') == {'FINISHED'}
    path = out / 'Desk-behavior.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
bpy.ops.wm.open_mainfile(filepath=str(path))
loaded = document(bpy.context.scene)
assert loaded.active.name == 'Arrival revised'
assert loaded.active.duration_ms == 3250
assert loaded.active.notes == 'Track the traveler into the square.'
assert any(w.get('sb_desk') for w in bpy.data.workspaces)
assert all(bpy.data.images[row['image']].packed_file for row in filmstrip.cache(bpy.context.scene)['boards'])
(out/'desk.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'idempotent_layout':True,'details_save_reopen':True,'delete_undo_preserves_drawing':True,'packed_filmstrip_reopen':True,'filmstrip_select_exact_target':True,'filmstrip_failure_preserves_cache_selection':True,'tools':tool_results,'human_tablet':'PENDING','visual_qa':'PENDING'},indent=2))
print('STORYBOARD_DESK_PASS', bpy.app.version_string)
