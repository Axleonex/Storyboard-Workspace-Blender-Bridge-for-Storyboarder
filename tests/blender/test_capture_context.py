"""Exercise callback/context changes during an admitted synchronous capture."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document,show_board,eevee_engine
from storyboarder_workspace.capture import render
addon.register()
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
source=bpy.context.scene;source.render.engine=eevee_engine(source)
bpy.ops.storyboard.new();target=bpy.context.scene
first=document(target).active_id
bpy.ops.storyboard.add();second=document(target).active_id
show_board(bpy.context,target,document(target),first)
def navigate(_):
    show_board(bpy.context,target,document(target),second)
bpy.app.handlers.render_post.append(navigate)
try:
    try:
        render.capture_board(bpy.context,target,document(target),source,source.camera)
        raise AssertionError('Concurrent navigation was accepted')
    except ValueError as exc:
        assert 'selection changed' in str(exc)
finally:
    bpy.app.handlers.render_post.remove(navigate)
assert document(target).active_id==second
assert not any(b.layers for b in document(target).boards)
assert not render.BUSY
def change_scene(_):
    bpy.context.window.scene=source
bpy.app.handlers.render_post.append(change_scene)
try:
    try:
        render.capture_board(bpy.context,target,document(target),source,source.camera)
        raise AssertionError('Changed window scene was accepted')
    except ValueError as exc:
        assert 'context changed' in str(exc)
finally:
    bpy.app.handlers.render_post.remove(change_scene)
bpy.context.window.scene=target
assert not any(b.layers for b in document(target).boards)
assert not render.BUSY
try:
    render.capture_board(bpy.context,target,document(target),source,target.camera)
    raise AssertionError('Wrong-scene camera accepted')
except ValueError: pass
assert not render.BUSY
checkpoint=(out/'before-load-race.blend').resolve()
bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint))
def load_file(_): bpy.ops.wm.open_mainfile(filepath=str(checkpoint))
bpy.app.handlers.render_post.append(load_file)
try:
    try:
        render.capture_board(bpy.context,target,document(target),source,source.camera)
        raise AssertionError('Replaced native scene was accepted')
    except (ReferenceError,ValueError,RuntimeError): pass
finally:
    if load_file in bpy.app.handlers.render_post: bpy.app.handlers.render_post.remove(load_file)
assert not render.BUSY
assert not any(b.layers for b in document(bpy.context.scene).boards)
(out/'capture-context.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'callback_navigation_rejects_publication':True,'changed_window_scene_rejected':True,'file_load_race_retains_checkpoint':True,'wrong_scene_camera_rejected':True,'busy_released':True,'two_window_human':'PENDING'}))
print('STORYBOARD_CAPTURE_CONTEXT_PASS',bpy.app.version_string)
