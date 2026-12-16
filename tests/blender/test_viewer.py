"""Run with --factory-startup --background --python-exit-code 1 --python ..."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import bpy
from scripts.create_demo import create_demo
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document, show_board, ensure_workspace
from storyboarder_workspace.drawing.adapter import drawing_object,add_test_stroke
from storyboarder_workspace.persistence.save import validate_art

out=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else ROOT/'.planning/evidence/runtime/host'
out.mkdir(parents=True,exist_ok=True)
addon.register()
demo=create_demo(out/'source')
original=demo.read_bytes()
assert bpy.ops.storyboard.import_scene(filepath=str(demo))=={'FINISHED'}
scene=bpy.context.scene
project=document(scene)
assert len(project.boards)==3
assert project.active_id==project.boards[0].id
count=len(bpy.data.workspaces)
ensure_workspace(bpy.context); ensure_workspace(bpy.context)
assert len(bpy.data.workspaces)==count
assert bpy.context.scene==scene
for board in project.boards:
    show_board(bpy.context,scene,project,board.id)
    assert scene['sb_indicator']==board.id
    assert bpy.context.object==drawing_object(scene,project,board)
    assert all(bpy.data.images.get(layer.image).packed_file for layer in board.layers)
assert demo.read_bytes()==original
show_board(bpy.context,scene,project,project.boards[0].id)
add_test_stroke(bpy.context.object)
source_data=bpy.context.object.data
assert bpy.ops.storyboard.duplicate()=={'FINISHED'}
cloned=document(scene)
assert len(cloned.boards)==4
assert bpy.context.object.data!=source_data
assert cloned.active.layers[0].image != cloned.boards[0].layers[0].image
assert bpy.ops.storyboard.move(delta=-1)=={'FINISHED'}
assert document(scene).boards[0].id==cloned.active_id
assert bpy.ops.storyboard.edit(name='Changed board',duration_ms=1750,notes='Persisted note',dialogue='Hello')=={'FINISHED'}
validate_art(scene)
assert bpy.ops.storyboard.save(filepath=str(out/'workspace.blend'))=={'FINISHED'}
(out/'viewer.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'scene':scene.name,'project':project.id,'boards':4,'source_unchanged':True,'independent_drawing':True,'independent_raster':True},indent=2))
addon.unregister(); addon.register(); addon.unregister()
assert not any(getattr(fn,'__module__','').startswith('storyboarder_workspace') for fn in bpy.app.handlers.save_pre)
print('STORYBOARD_VIEWER_PASS',bpy.app.version_string)
