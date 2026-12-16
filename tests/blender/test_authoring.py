import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document,show_board,assert_target
from storyboarder_workspace.drawing.adapter import add_test_stroke
addon.register()
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
bpy.ops.storyboard.new()
scene=bpy.context.scene;first=document(scene).active_id
add_test_stroke(bpy.context.object)
bpy.ops.storyboard.add();second=document(scene).active_id
for i in range(20):
    project=document(scene)
    show_board(bpy.context,scene,project,first if i%2==0 else second)
    obj=assert_target(bpy.context,scene,project)
    add_test_stroke(obj)
first_obj=scene.objects[document(scene).boards[0].object_name]
second_obj=scene.objects[document(scene).boards[1].object_name]
assert len(first_obj.data.layers[0].frames[0].drawing.strokes)==11
assert len(second_obj.data.layers[0].frames[0].drawing.strokes)==10
# Real Blender undo stack, including the authoritative Text datablock.
bpy.context.preferences.edit.use_global_undo=True
bpy.ops.ed.undo_push(message='Before storyboard metadata')
bpy.ops.storyboard.edit(name='Undo me',duration_ms=1234,notes='Undo note',dialogue='')
bpy.ops.ed.undo_push(message='After storyboard metadata')
assert document(bpy.context.scene).active.name=='Undo me'
bpy.ops.ed.undo()
assert document(bpy.context.scene).active.name!='Undo me'
bpy.ops.ed.redo()
assert document(bpy.context.scene).active.name=='Undo me'
from storyboarder_workspace.persistence.save import undo_post
scene=bpy.context.scene;project=document(scene)
scene['sb_indicator']='ambiguous-after-undo'
undo_post(None)
assert scene['sb_indicator']==''
show_board(bpy.context,scene,project,project.active_id)
assert_target(bpy.context,scene,project)
(out/'authoring.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'alternating_navigation_strokes':20,'undo_redo_metadata':True,'human_tablet':'PENDING'}))
print('STORYBOARD_AUTHORING_PASS',bpy.app.version_string)
