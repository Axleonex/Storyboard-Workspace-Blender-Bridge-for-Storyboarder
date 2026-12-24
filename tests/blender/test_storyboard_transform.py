"""Exercise the Desk transform using native objects, real copies and saved data."""
from math import radians
from pathlib import Path
from types import SimpleNamespace
import bpy
from mathutils import Vector
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.create_demo import create_demo
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document, rebuild_raster
from storyboarder_workspace.desk import transform, transfer, ui
from storyboarder_workspace.drawing.adapter import add_test_stroke, drawing_strokes

out = Path(sys.argv[sys.argv.index('--') + 1])
addon.register()
context = bpy.context
target = context.scene
assert not bpy.ops.storyboard.transform_desk.poll()
assert bpy.ops.storyboard.import_scene(filepath=str(create_demo(out/'source'))) == {'FINISHED'}
scene = context.scene
scene.sb_desk_target = target
project = document(scene)
active = project.active
frame = scene.frame_current
ink = scene.objects[active.object_name]
add_test_stroke(ink)
before = project.dumps()
assert bpy.ops.storyboard.transform_desk.get_rna_type().properties['action'].is_hidden
# Simulate opening a file saved before the canvas tag was introduced.
del scene.camera['sb_canvas_owner']


def apply(action, error=None):
    try:
        result = bpy.ops.storyboard.transform_desk(action=action)
    except RuntimeError as exc:
        assert error and error in str(exc), str(exc)
        return
    assert not error and result == {'FINISHED'}


def members():
    return [obj for obj in scene.objects if obj.get('sb_role') in {'ink', 'raster'}]


def near(actual, expected):
    assert all(abs(a - b) < .0001 for row, goal in zip(actual, expected) for a, b in zip(row, goal))


class Record:
    def __init__(self):
        self.buttons = {}
        self.props = []

    def row(self, **kwargs):
        return self

    column = box = row

    def operator(self, idname, text, **kwargs):
        self.buttons[text] = SimpleNamespace()
        return self.buttons[text]

    def label(self, **kwargs):
        pass

    def prop(self, owner, key, **kwargs):
        assert hasattr(owner, key)
        self.props.append(key)


def draw():
    layout = Record()
    ui.SB_PT_storyboard_transform.draw(SimpleNamespace(layout=layout), context)
    assert layout.buttons['Match 3D Rotation'].action == 'MATCH'
    return layout


assert 'Move, Rotate and Scale' in draw().buttons
apply('MATCH', 'Add Board Image')
assert transform.root_for(scene) is None
other = bpy.data.objects.new('Other', None)
scene.collection.objects.link(other)
ink.parent = other
apply('FRONT', 'already has a parent')
assert transform.root_for(scene) is None and not scene.camera.parent
ink.parent = None
context.view_layer.update()
initial = {o.name: o.matrix_world.copy() for o in members() + [scene.camera]}
assert any(o.hide_get() for o in members())
scene.tool_settings.gpencil_stroke_placement_view3d = 'ORIGIN'
scene.tool_settings.gpencil_sculpt.lock_axis = 'VIEW'
apply('FRONT')
assert scene.tool_settings.gpencil_sculpt.lock_axis == 'AXIS_Z'
root = transform.root_for(scene)
assert 'rotation_euler' in draw().props
assert all(o.parent == root for o in members() + [scene.camera])
assert (root.matrix_world.to_3x3() @ Vector((0, 0, 1)) - Vector((0, -1, 0))).length < .0001
assert not other.parent
apply('FRONT')
root.location = (3, 1, 7)
context.view_layer.update()
for obj in members() + [scene.camera]:
    near(obj.matrix_world, root.matrix_world @ initial[obj.name])
assert document(scene).dumps() == before and scene.frame_current == frame
apply('SIDE')
assert (root.matrix_world.to_3x3() @ Vector((0, 0, 1)) - Vector((1, 0, 0))).length < .0001
apply('FLAT')
assert tuple(root.location) == (3, 1, 7)
apply('RESET')
assert scene.tool_settings.gpencil_sculpt.lock_axis == 'VIEW'
for obj in members() + [scene.camera]:
    near(obj.matrix_world, initial[obj.name])
copies = transfer.send(context, all_boards=True, target=target)
for obj in copies.objects:
    obj.rotation_euler.x = radians(90)
context.view_layer.update()
context.window.scene = scene
apply('MATCH')
assert abs(root.rotation_euler.x - radians(90)) < .0001
copies.objects[0].rotation_euler.x = radians(45)
context.window.scene = target
context.view_layer.update()
context.window.scene = scene
apply('MATCH', 'different ways')
assert abs(root.rotation_euler.x - radians(90)) < .0001
scene.sb_transform_reference = copies.objects[0]
apply('MATCH')
assert abs(root.rotation_euler.x - radians(45)) < .0001
assert bpy.ops.storyboard.desk_fit() == {'FINISHED'}
view = transform.canvas_area(context).spaces.active.region_3d
apply('VIEW')
assert view.view_perspective == 'ORTHO'
apply('VIEW')
assert view.view_perspective == 'CAMERA'
apply('FRONT')
assert bpy.ops.storyboard.desk_trace() == {'FINISHED'}
assert ink.mode.startswith('PAINT') and ink.data.layers.active.name == 'Trace'
add_test_stroke(ink)
assert len(drawing_strokes(ink)) == 1
bpy.ops.object.mode_set(mode='OBJECT')
rebuild_raster(scene, project, active)
assert bpy.ops.storyboard.duplicate() == {'FINISHED'}
assert bpy.ops.storyboard.add() == {'FINISHED'}
assert all(o.parent == root for o in members())
assert len(document(scene).boards) == 5
root.location = (1, 2, 3)
scene_name = scene.name
path = str(out/'rotated.blend')
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
scene = bpy.data.scenes[scene_name]
root = transform.root_for(scene)
assert root and tuple(root.location) == (1, 2, 3)
assert abs(root.rotation_euler.x - radians(90)) < .0001
assert all(o.parent == root for o in members() + [scene.camera])
apply('RESET')
assert scene.tool_settings.gpencil_sculpt.lock_axis == 'VIEW'
apply('MATCH')
assert abs(root.rotation_euler.x - radians(45)) < .0001
assert scene.sb_transform_reference and tuple(root.location) == (0, 0, 0)
print('PASS hidden boards, camera, 3D match, trace, new boards, reset and reopen')
