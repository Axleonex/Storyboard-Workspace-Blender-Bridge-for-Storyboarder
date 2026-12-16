import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from storyboarder_workspace.reference import display
from storyboarder_workspace.host.workspace import document
addon.register()
out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
bpy.ops.wm.open_mainfile(filepath=str(out/'references.blend'))
animation=bpy.context.scene
data=display.cache(animation)
assert animation.frame_current==55 and animation.sb_ref_start==10
assert display.current(animation)['name']=='Encounter'
slot=display.camera_slot(animation)
assert slot.show_background_image and slot.image.name==data['boards'][1]['image']
expected=json.loads((out/'reference.json').read_text())['cache_hashes']
for row in data['boards']:
    image=bpy.data.images[row['image']]
    assert hashlib.sha256(image.packed_file.data).hexdigest()==expected[row['id']]
source=animation.sb_ref_source
assert document(source).active.name=='Arrival'
obj=bpy.data.objects[document(source).active.object_name]
assert len(obj.data.layers[0].frames[0].drawing.strokes)==1
original_data=animation.camera.data
bpy.ops.storyboard.toggle_reference()
assert animation.camera.data==original_data and not animation.sb_ref_enabled
assert animation.camera.data.lens==42 and animation.camera.data.animation_data
assert len(animation.camera.data.background_images)==1
assert animation.camera.data.background_images[0].image.name=='User original background'
(out/'reference-reopen.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,
 'packed_without_original_media':True,'correct_board_at_saved_frame':True,'source_ink_retained':True,
 'original_camera_restored_after_reopen':True},indent=2))
print('STORYBOARD_REFERENCE_REOPEN_PASS',bpy.app.version_string)
