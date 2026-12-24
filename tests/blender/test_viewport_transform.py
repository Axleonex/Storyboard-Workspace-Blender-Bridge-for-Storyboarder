"""Regular viewport and linked scene controls must work outside the Desk."""
from pathlib import Path
from types import SimpleNamespace
from math import radians
import sys
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.host.workspace import document
from storyboarder_workspace.desk import ui, transform, playhead

out = Path(sys.argv[sys.argv.index('--') + 1])
addon.register()
ctx = bpy.context
target = ctx.scene
original_camera = target.camera.matrix_world.copy()
assert not bpy.ops.storyboard.transform_desk.poll()
assert bpy.ops.storyboard.import_scene(filepath=str(create_demo(out/'demo'))) == {'FINISHED'}
source = ctx.scene
source.sb_desk_target = target
project = document(source)
frame = source.frame_current
width = source.camera.data.ortho_scale
workspace = ctx.workspace
assert not workspace.get('sb_desk')


def apply(action):
    assert bpy.ops.storyboard.transform_desk(action=action) == {'FINISHED'}


def expect_error(action, message):
    try:
        apply(action)
    except RuntimeError as exc:
        assert message in str(exc), str(exc)
    else:
        raise AssertionError('Unexpected success')


def near(a, b):
    assert all(abs(x-y) < .0001 for x, y in zip(a, b)), (a, b)


class Recorder:
    def __init__(self):
        self.props = []
        self.buttons = {}

    def row(self, **kwargs):
        return self

    column = box = separator = row

    def label(self, **kwargs):
        pass

    def prop(self, owner, key, **kwargs):
        assert hasattr(owner, key)
        self.props.append(key)

    def operator(self, name, text='', **kwargs):
        self.buttons[text] = SimpleNamespace()
        return self.buttons[text]


def panel():
    layout = Recorder()
    for cls in (ui.SB_PT_storyboard_transform, ui.SB_PT_scene_references, ui.SB_PT_drawing_layers):
        assert cls.poll(ctx) and cls.bl_category == 'Storyboard'
        cls.draw(SimpleNamespace(layout=layout), ctx)
    return layout


assert 'Draw on Trace Layer' in panel().buttons
apply('ENABLE')
root = transform.root_for(source)
assert 'sb_storyboard_scale' in panel().props
source.sb_storyboard_scale = 2
assert source.camera.data.ortho_scale == 2 * width
assert bpy.ops.storyboard.desk_send(all_boards=True) == {'FINISHED'}
assert ctx.scene == target and ctx.workspace == workspace
cards = transform.group_for(ctx, source)
assert len(cards) == 3 and 'Match Storyboard Transform' in panel().buttons
spacing = cards[1].location.x
for card in cards:
    card.rotation_euler.x = radians(90)
apply('MATCH')
assert abs(root.rotation_euler.x - radians(90)) < .0001
assert not cards[0].parent
apply('LINK')
apply('LINK')
assert 'Unlink Board Images' in panel().buttons
expect_error('MATCH', 'Unlink this row')
assert all(card.parent == root for card in cards)
root.location = (1, 2, 3)
ctx.view_layer.update()
near(cards[0].matrix_world.translation, Vector((1, 2, 3)))
near(cards[1].matrix_world.translation, Vector((1 + 2 * spacing, 2, 3)))
apply('SIDE')
near(cards[1].matrix_world.translation, Vector((1, 2 + 2 * spacing, 3)))
near(cards[0].matrix_world.to_quaternion() @ Vector((0,0,1)), Vector((1,0,0)))
apply('FRONT')
assert ctx.scene == target and ctx.workspace == workspace
assert target.camera.matrix_world == original_camera
assert bpy.ops.storyboard.desk_trace(in_scene=True) == {'FINISHED'}
trace = ctx.object
assert trace.parent == cards[0]
bpy.ops.object.mode_set(mode='OBJECT')
trace_name = trace.name
apply('RESET')
near(root.scale, (1, 1, 1))
assert source.camera.data.ortho_scale == width
target.sb_desk_reference_opacity = .33
target.sb_desk_reference_scale = .65
assert bpy.ops.storyboard.desk_send(all_boards=False) == {'FINISHED'}
assert ctx.scene == target and ctx.workspace == workspace
extra = ctx.object
assert not extra.parent and extra not in cards
assert abs(extra.color[3] - .33) < .001 and abs(extra.empty_display_size - 5.2) < .001
extra.rotation_euler.x = radians(15)
apply('MATCH')
assert abs(root.rotation_euler.x - radians(15)) < .001
target.sb_ref_source = source
target.sb_desk_source = None
assert transform.source_for(target) == source
target.sb_desk_source = source
target.sb_ref_source = None
ctx.view_layer.objects.active = None
expect_error('LINK', 'Select one image')
ctx.view_layer.objects.active = cards[0]
apply('FRONT')
source.sb_storyboard_scale = 1.5
root.location = (2, 3, 4)
ctx.view_layer.update()
assert document(source).dumps() == project.dumps() and source.frame_current == frame
assert not extra.parent
playhead.started(source)
assert not bpy.ops.storyboard.transform_desk.poll()
playhead.stopped(source)
file = str(out/'matched.blend')
bpy.ops.wm.save_as_mainfile(filepath=file)
bpy.ops.wm.open_mainfile(filepath=file, use_scripts=False)
target = ctx.scene
source = target.sb_desk_source
root = transform.root_for(source)
cards = transform.group_for(ctx, source)
assert len(cards) == 3
assert target.objects[trace_name].parent == cards[0]
assert all(card.parent == root for card in cards)
near(cards[0].matrix_world.translation, (2, 3, 4))
old = [o.matrix_world.copy() for o in cards]
apply('UNLINK')
apply('RESET')
for obj, previous in zip(cards, old):
    assert not obj.parent
    for a,b in zip(obj.matrix_world, previous):
        near(a,b)
assert source.camera.data.ortho_scale == width
print('PASS viewport transforms, scale, linked images, independent copies, drawing, persistence and unlink')
