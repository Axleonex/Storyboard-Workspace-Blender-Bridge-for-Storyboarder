import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from storyboarder_workspace.host.workspace import document
from storyboarder_workspace.persistence.save import validate_art,label
addon.register()
out=Path(sys.argv[sys.argv.index('--')+1])
bpy.ops.wm.open_mainfile(filepath=str(out/'workspace.blend'))
project=document(bpy.context.scene)
assert len(project.boards)==4
assert project.active.name=='Changed board'
assert project.active.notes=='Persisted note'
assert project.active.duration_ms==1750
obj=bpy.data.objects[project.active.object_name]
assert len(obj.data.layers[0].frames[0].drawing.strokes)==1
assert all(bpy.data.images.get(l.image).packed_file for b in project.boards for l in b.layers)
validate_art(bpy.context.scene)
assert not label(bpy.context.scene).startswith('Incomplete')
(out/'roundtrip.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'native_strokes':True,'packed_raster':True,'metadata':True}))
print('STORYBOARD_ROUNDTRIP_PASS',bpy.app.version_string)
