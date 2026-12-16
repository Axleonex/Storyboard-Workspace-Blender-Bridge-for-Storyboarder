import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.host.workspace import document,write_document,assert_target
from storyboarder_workspace.persistence import save
addon.register()
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
source=create_demo(out/'source')
bpy.ops.storyboard.import_scene(filepath=str(source))
scene=bpy.context.scene;project=document(scene)
image=bpy.data.images[project.active.layers[0].image]
bpy.data.images.remove(image,do_unlink=True)
try:
    save.validate_art(scene);raise AssertionError('missing art accepted')
except ValueError: pass
save.save_pre(None);save.save_post(None)
assert save.label(scene).startswith('Incomplete:')
assert bpy.ops.storyboard.relink(filepath=project.active.layers[0].path,layer_index=0)=={'FINISHED'}
save.validate_art(scene)
scene['sb_indicator']='wrong'
try:
    assert_target(bpy.context,scene,document(scene));raise AssertionError('ambiguous target accepted')
except ValueError: pass
scene['sb_indicator']=project.active_id
old=document(scene).active.object_name
obj=scene.objects[old];obj['sb_board']='wrong'
try:
    save.validate_art(scene);raise AssertionError('wrong drawing accepted')
except ValueError: pass
obj['sb_board']=project.active_id
save.save_fail(None);assert 'failed' in save.label(scene)
save.validate_art(scene)
(out/'recovery.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'missing_art_not_saved_as_complete':True,'relink':True,'ambiguous_target_rejected':True,'wrong_drawing_identity_rejected':True,'failed_save_status':True}))
print('STORYBOARD_RECOVERY_PASS',bpy.app.version_string)
