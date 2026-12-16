import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document,eevee_engine
from storyboarder_workspace.capture import render
from storyboarder_workspace.drawing.adapter import add_test_stroke

addon.register()
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
source=bpy.context.scene;camera=source.camera
source.render.engine=eevee_engine(source)
original=(source.camera,source.render.filepath,source.render.resolution_x,source.render.resolution_y,source.render.resolution_percentage)
assert bpy.ops.storyboard.new()=={'FINISHED'}
target=bpy.context.scene;project=document(target)
render.capture_board(bpy.context,target,project,source,camera)
assert original==(source.camera,source.render.filepath,source.render.resolution_x,source.render.resolution_y,source.render.resolution_percentage)
first=document(target).active.layers[0].image
source.objects.get('Cube').location.x=2
assert document(target).active.layers[0].image==first
project=document(target)
def fail(stage): raise RuntimeError('injected interruption')
try:
    render.capture_board(bpy.context,target,project,source,camera,failpoint=fail)
    raise AssertionError('Expected failure')
except RuntimeError as exc:
    assert str(exc)=='injected interruption'
assert document(target).active.layers[0].image==first
with render.render_lock():
    try:
        with render.render_lock(): pass
        raise AssertionError('Expected busy rejection')
    except ValueError: pass
assert not render.BUSY
add_test_stroke(bpy.context.object)
files=render.render_boards(bpy.context,target,document(target),out/'render',width=320)
assert Path(next(iter(files.values()))).is_file()
assert bpy.ops.storyboard.save(filepath=str(out/'capture.blend'))=={'FINISHED'}
bpy.ops.wm.open_mainfile(filepath=str((out/'capture.blend').resolve()))
reopened=document(bpy.context.scene)
assert bpy.data.images[reopened.active.layers[0].image].packed_file
assert len(bpy.data.objects[reopened.active.object_name].data.layers[0].frames[0].drawing.strokes)==1
(out/'capture.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'frozen_capture':True,'source_settings_restored':True,'failed_capture_retains_prior':True,'nested_capture_rejected':True,'board_render':list(files.values())},indent=2))
print('STORYBOARD_CAPTURE_PASS',bpy.app.version_string)
