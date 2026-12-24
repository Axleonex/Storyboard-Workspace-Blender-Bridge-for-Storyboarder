"""Test the visibility switches independently of playback, input and board selection."""
from pathlib import Path
from types import SimpleNamespace
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.host.workspace import document
from storyboarder_workspace.desk import filmstrip, playhead, ui

out = Path(sys.argv[sys.argv.index('--') + 1])
addon.register()
ctx = bpy.context
target = ctx.scene
assert bpy.ops.storyboard.import_scene(filepath=str(create_demo(out/'source'))) == {'FINISHED'}
source = ctx.scene
project = document(source)
assert source.sb_show_desk_cards and not source.sb_show_standard_cards
assert not target.get('sb_document')
assert not ctx.workspace.get('sb_desk')
area = next(a for a in ctx.screen.areas if a.type == 'DOPESHEET_EDITOR' and a.ui_type == 'TIMELINE')
region = next(r for r in area.regions if r.type == 'WINDOW')


class Header:
    def __init__(self):
        self.layout = self
        self.props = []
        self.buttons = []

    def prop(self, owner, key, **kwargs):
        self.props.append((owner, key))

    def row(self, **kwargs):
        return self

    def label(self, **kwargs):
        pass

    def operator(self, name, **kwargs):
        self.buttons.append(name)
        return SimpleNamespace()


def check(desk, visible):
    if desk:
        ctx.workspace['sb_desk'] = True
    else:
        ctx.workspace.pop('sb_desk', None)
    with ctx.temp_override(area=area, region=region):
        assert filmstrip.timeline_source(ctx) == (source if visible else None)
        header = Header()
        filmstrip.draw_visibility(header, ctx)
        assert header.props == [(source, 'sb_show_desk_cards' if desk else 'sb_show_standard_cards')]
        filmstrip.draw_header(header, ctx)
        assert bool(header.buttons) == visible
        cards = desk and visible and source == ctx.scene and source.sb_desk_strip_mode == 'CARDS'
        assert bpy.ops.storyboard.desk_click.poll() == cards
        assert bpy.ops.storyboard.desk_page.poll() == cards
        assert bpy.ops.storyboard.desk_board_length.poll() == (
            desk and visible and source == ctx.scene and not cards)
        if visible and not desk:
            assert 'storyboard.desk_fit_timeline' in header.buttons
            assert 'storyboard.desk_board_length' not in header.buttons
            fake = SimpleNamespace(type='WINDOW', width=1200, height=100,
                                   view2d=SimpleNamespace(region_to_view=lambda x, y: (x / 4, 0)))
            view = SimpleNamespace(workspace=ctx.workspace, scene=ctx.scene, preferences=ctx.preferences,
                                   area=SimpleNamespace(regions=[fake]))
            geometry = filmstrip._geometry(view, *filmstrip.timeline_snapshot(source, ctx.scene))
            assert 'playhead_x' in geometry and len(geometry['cards']) == 3
            return geometry


panel = Header()
ui.SB_PT_timeline_cards.draw(panel, ctx)
assert panel.props == [(source, 'sb_show_desk_cards'), (source, 'sb_show_standard_cards')]
for mode in ('TIMELINE', 'CARDS'):
    source.sb_desk_strip_mode = mode
    for desk in (True, False):
        for standard in (True, False):
            source.sb_show_desk_cards = desk
            source.sb_show_standard_cards = standard
            check(True, desk)
            check(False, standard)
            assert source.sb_desk_strip_mode == mode
assert project.dumps() == document(source).dumps()
source.sb_desk_strip_mode = 'TIMELINE'
source.frame_set(37)
playhead.apply_pending()
assert document(source).active_id == project.boards[1].id
source.sb_desk_disable_timeline_display = True
source.frame_set(85)
playhead.apply_pending()
assert document(source).active_id == project.boards[1].id
source.sb_show_standard_cards = True
assert check(False, True)['active_id'] == project.boards[1].id
playhead.started(source)
source.frame_set(1)
playhead.apply_pending()
assert playhead.active(source) == project.boards[0].id
playhead.stopped(source)
assert document(source).active_id == project.boards[0].id
source_name, target_name = source.name, target.name
ctx.window.scene = target
with ctx.temp_override(area=area, region=region):
    assert filmstrip.timeline_source(ctx, include_hidden=True) is None
target.sb_ref_source = source
target.render.fps = 30
target.render.fps_base = 1
target.sb_ref_start = 11
target.frame_set(56)
prior = document(source).dumps()
geo = check(False, True)
assert geo['cards'][0]['rect'][0] == 44 and geo['cards'][0]['rect'][2] == 180
assert geo['active_id'] == project.boards[1].id
assert bpy.ops.storyboard.desk_refresh() == {'FINISHED'}
assert ctx.scene == target and target.frame_current == 56 and document(source).dumps() == prior
assert len(filmstrip.cache(source)['boards']) == 3
target.sb_ref_source = None
target.sb_desk_source = source
assert check(False, True)['cards'][0]['rect'][0] == 4
area.spaces.active.mode = 'ACTION'
with ctx.temp_override(area=area):
    assert filmstrip.timeline_source(ctx, include_hidden=True) is None
area.spaces.active.mode = 'TIMELINE'
path = str(out/'cards.blend')
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
source = bpy.data.scenes[source_name]
assert not source.sb_show_desk_cards and source.sb_show_standard_cards
assert source.sb_desk_disable_timeline_display
assert bpy.data.scenes[target_name].sb_desk_source == source
addon.unregister()
assert not hasattr(bpy.types.Scene, 'sb_show_standard_cards')
assert not hasattr(bpy.types.Scene, 'sb_show_desk_cards')
print('PASS all visibility combinations, native input, FPS, linked scene refresh, playhead, persistence')
