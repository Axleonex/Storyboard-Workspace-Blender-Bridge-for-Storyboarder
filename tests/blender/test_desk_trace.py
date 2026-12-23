"""Trace in the current Desk and opt into 3D tracing only when requested."""
from pathlib import Path
from types import SimpleNamespace
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from scripts.create_demo import create_demo
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document
from storyboarder_workspace.desk.ui import _draw_trace_layers
from storyboarder_workspace.drawing.adapter import add_test_stroke, drawing_strokes, PAINT_MODE

out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
addon.register()
target = bpy.context.scene
assert bpy.ops.storyboard.import_scene(filepath=str(create_demo(out / 'source'))) == {'FINISHED'}
desk = bpy.context.scene
desk.sb_desk_target = target
desk.sb_desk_strip_mode = 'TIMELINE'
project = document(desk)
first, middle, last = project.boards
assert bpy.ops.storyboard.select(board_id=middle.id, seek_timeline=True) == {'FINISHED'}
desk.frame_set(desk.frame_current + 3)
frame = desk.frame_current
before = document(desk).dumps()
scene_count = len(bpy.data.scenes)
ink = desk.objects[middle.object_name]
add_test_stroke(ink)
original = ink.data.layers.active
assert bpy.ops.storyboard.desk_trace() == {'FINISHED'}
print('Trace destination:', bpy.context.scene.name, 'source boards:', len(document(desk).boards))
assert bpy.context.scene == desk and len(bpy.data.scenes) == scene_count
assert target.sb_desk_source is None
assert document(desk).dumps() == before and desk.frame_current == frame
assert bpy.context.object == ink and ink.mode == PAINT_MODE
assert ink.data.layers.active == ink.data.layers['Trace']
assert len(ink.data.layers) == 2 and len(drawing_strokes(ink)) == 0
add_test_stroke(ink)
assert bpy.ops.storyboard.desk_trace() == {'FINISHED'}
assert len(ink.data.layers) == 2 and len(drawing_strokes(ink)) == 1
# Record the native controls drawn for the active board, then execute their actual indices.
class LayerPanel:
    def __init__(self, context):
        self.buttons = {}
        self.picker = None
        self.labels = []
        _draw_trace_layers(self, context)

    def row(self, **kwargs):
        return self

    def label(self, text):
        self.labels.append(text)

    def operator(self, name, text, depress):
        assert name == 'grease_pencil.layer_active'
        self.buttons[text] = SimpleNamespace(selected=depress)
        return self.buttons[text]

    def prop_search(self, layers, prop, data, collection, text):
        assert prop == 'active' and collection == 'layers'
        self.picker = data


empty = LayerPanel(SimpleNamespace(scene=desk, object=None))
assert not empty.buttons and empty.labels
panel = LayerPanel(bpy.context)
if bpy.app.version >= (4, 3, 0):
    assert panel.buttons['Trace'].selected and not panel.buttons['Ink'].selected
    for name in ('Ink', 'Ink', 'Trace', 'Ink'):
        already_active = ink.data.layers.active == ink.data.layers[name]
        result = bpy.ops.grease_pencil.layer_active(layer=panel.buttons[name].layer)
        assert result == {'FINISHED'} or (already_active and result == {'CANCELLED'})
        assert ink.data.layers.active == ink.data.layers[name]
        assert LayerPanel(bpy.context).buttons[name].selected
        assert bpy.context.scene == desk and desk.frame_current == frame
    extra = ink.data.layers.new('Corrections', set_active=True)
    assert LayerPanel(bpy.context).picker == ink.data
    ink.data.layers.remove(extra)
else:
    assert panel.picker == ink.data
ink.data.layers.active = original
assert len(drawing_strokes(ink)) == 1
assert bpy.ops.storyboard.select(board_id=last.id, seek_timeline=True) == {'FINISHED'}
assert document(desk).active_id == last.id
assert bpy.ops.storyboard.select(board_id=middle.id, seek_timeline=True) == {'FINISHED'}
desk.sb_desk_disable_timeline_display = True
desk.frame_set(1)
assert bpy.ops.storyboard.desk_trace() == {'FINISHED'}
assert bpy.context.object == ink and desk.frame_current == 1
assert len(drawing_strokes(ink)) == 1
assert len(desk.objects[first.object_name].data.layers) == 1
desk.frame_set(frame)
assert bpy.ops.storyboard.desk_trace(in_scene=True) == {'FINISHED'}
assert bpy.context.scene == target and target.sb_desk_source == desk
assert bpy.context.object['sb_role'] == 'trace'
assert bpy.ops.storyboard.desk_return() == {'FINISHED'}
assert bpy.context.scene == desk and desk.frame_current == frame
assert document(desk).dumps() == before and len(drawing_strokes(ink)) == 1
assert bpy.ops.wm.save_as_mainfile(filepath=str(out/'trace.blend')) == {'FINISHED'}
assert bpy.ops.wm.open_mainfile(filepath=str(out/'trace.blend')) == {'FINISHED'}
desk = bpy.context.scene
assert document(desk).dumps() == before
assert len(drawing_strokes(desk.objects[middle.object_name])) == 1
print('PASS trace in Desk, repeat, original ink, manual selection, 3D return and reopen')
