"""Install the actual archive with Blender's extension installer into an isolated repo."""
import sys,json,hashlib,shutil,importlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy,addon_utils
from scripts.create_demo import create_demo
sys.path.remove(str(ROOT))
out=Path(sys.argv[sys.argv.index('--')+1]).resolve();out.mkdir(parents=True,exist_ok=True)
receipt=json.loads((ROOT/'dist'/'release.json').read_text(encoding='utf-8'))
extension=bpy.app.version >= (4, 2, 0)
archive=ROOT/'dist'/receipt['archive' if extension else 'legacy_archive']
if extension:
    repo=bpy.context.preferences.extensions.repos.new(name='Storyboard Isolated Test',module='sbp_test',custom_directory=str(out/'extensions'))
    assert bpy.ops.extensions.package_install_files(filepath=str(archive),repo=repo.module,enable_on_install=True)=={'FINISHED'}
    module='bl_ext.'+repo.module+'.storyboarder_workspace'
else:
    assert bpy.ops.preferences.addon_install(filepath=str(archive))=={'FINISHED'}
    module='storyboarder_workspace'
    assert addon_utils.enable(module, default_set=True)
assert addon_utils.check(module)[1]
installed=Path(importlib.import_module(module).__file__).resolve()
assert not installed.is_relative_to(ROOT/'storyboarder_workspace'), installed
workspace=importlib.import_module(module+'.host.workspace')
drawing=importlib.import_module(module+'.drawing.adapter')
playhead=importlib.import_module(module+'.desk.playhead')
source=create_demo(out/'source')
assert bpy.ops.storyboard.import_scene(filepath=str(source))=={'FINISHED'}
scene=bpy.context.scene;project=workspace.document(scene)
second=project.boards[1].id
scene.frame_set(playhead.update_range(scene,project)[1][1])
playhead.apply_pending()
assert workspace.document(scene).active_id==second and bpy.context.object['sb_board']==second
scene.sb_desk_disable_timeline_display=True
playhead.apply_pending()
assert not playhead.active(scene)
scene.frame_set(1)
assert workspace.document(scene).active_id==second
drawing.add_test_stroke(bpy.context.object)
project=workspace.document(scene)
bpy.ops.storyboard.new()
assert workspace.document(bpy.context.scene).id!=project.id
bpy.context.window.scene=scene
workspace.show_board(bpy.context,scene,project,project.active_id)
assert bpy.context.object.get('sb_project')==project.id
workspace.ensure_workspace(bpy.context);workspace.ensure_workspace(bpy.context)
assert len([w for w in bpy.data.workspaces if w.get('sb_workspace')])==1
original=out/'installed.blend'
assert bpy.ops.storyboard.save(filepath=str(original))=={'FINISHED'}
moved=out/'moved'/'portable.blend';moved.parent.mkdir(exist_ok=True);shutil.copyfile(original,moved)
folder=source.parent.resolve();assert folder.is_relative_to(out)
folder.rename(out/'source-unavailable')
addon_utils.disable(module,default_set=True)
assert not any(getattr(fn,'__module__','').startswith(module) for fn in bpy.app.handlers.save_pre)
assert not hasattr(bpy.types.Scene,'sb_source_camera')
assert not hasattr(bpy.types.Scene,'sb_desk_disable_timeline_display')
addon_utils.enable(module,default_set=True)
bpy.ops.wm.open_mainfile(filepath=str(moved))
loaded=workspace.document(bpy.context.scene)
assert loaded.id==project.id and len(loaded.boards)==3
assert loaded.active_id==second
assert bpy.context.scene.sb_desk_disable_timeline_display
obj=bpy.data.objects[loaded.active.object_name]
assert len(drawing.drawing_strokes(obj))==1
assert all(bpy.data.images[l.image].packed_file for b in loaded.boards for l in b.layers)
assert bpy.data.sounds[loaded.boards[0].audio_sound].packed_file
native_handlers=[fn for fn in bpy.app.handlers.save_pre if getattr(fn,'__module__','').startswith(module)]
assert sorted(fn.__name__ for fn in native_handlers)==['before_save','save_pre']
(out/'release-lifecycle.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'installer':'extension' if extension else 'legacy','disable_reenable_cleanup':True,'moved_blend_without_original_media':True,'packed_audio':True,'workspace_idempotent':True,'distinct_project_switching':True},indent=2))
print('STORYBOARD_RELEASE_PASS',bpy.app.version_string)
