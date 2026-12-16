"""Actual native reference build, frame ownership, failure and lifecycle checks."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
from scripts.create_demo import create_demo
out=Path(sys.argv[sys.argv.index('--')+1]).resolve();out.mkdir(parents=True,exist_ok=True)
import importlib
module='storyboarder_workspace'
archive_sha=None
if '--archive' in sys.argv:
    archive=Path(sys.argv[sys.argv.index('--archive')+1]).resolve()
    repo=bpy.context.preferences.extensions.repos.new(name='Storyboard Reference Isolated',module='sb_ref_test',custom_directory=str(out/'extensions'))
    assert bpy.ops.extensions.package_install_files(filepath=str(archive),repo=repo.module,enable_on_install=True)=={'FINISHED'}
    module='bl_ext.'+repo.module+'.storyboarder_workspace'
    archive_sha=hashlib.sha256(archive.read_bytes()).hexdigest()
addon=importlib.import_module(module)
workspace=importlib.import_module(module+'.host.workspace')
document=workspace.document
add_test_stroke=importlib.import_module(module+'.drawing.adapter').add_test_stroke
display=importlib.import_module(module+'.reference.display')
render=importlib.import_module(module+'.capture.render')
if archive_sha is None:
    addon.register()
animation=bpy.context.scene;animation.render.fps=30
original_camera=animation.camera
original_data=original_camera.data
original_data.use_fake_user=False
user_background=original_data.background_images.new()
user_image=bpy.data.images.new('User original background',width=16,height=16)
user_background.image=user_image;user_background.alpha=.17
assert bpy.ops.storyboard.import_scene(filepath=str(create_demo(out/'source')))=={'FINISHED'}
source=bpy.context.scene
add_test_stroke(bpy.context.object)
before=document(source).dumps()
source.sb_ref_target=animation
source.sb_desk_notes = 'Unsaved source draft'
show_board = workspace.show_board


def show_board_before_details_binding(context, scene, project, board_id):
    return show_board(context, scene, project, board_id)


# A live extension upgrade can retain the earlier board-selection signature.
workspace.show_board = show_board_before_details_binding
try:
    assert bpy.ops.storyboard.build_reference(launch=True)=={'FINISHED'}
finally:
    workspace.show_board = show_board
assert source.sb_desk_notes == 'Unsaved source draft'
assert bpy.context.scene==animation
assert document(source).dumps()==before
data=display.cache(animation)
assert [(r['start'],r['end']) for r in data['boards']]==[(1,46),(46,106),(106,181)]
assert all(bpy.data.images[r['image']].packed_file for r in data['boards'])
assert animation.camera==original_camera
assert original_data.background_images[0].image==user_image
assert abs(original_data.background_images[0].alpha-.17)<.00001
assert animation.camera.data.background_images[0].image==user_image
for frame,index in [(1,0),(45,0),(46,1),(105,1),(106,2),(180,2)]:
    animation.frame_set(frame)
    row=display.current(animation);slot=display.camera_slot(animation)
    assert row['id']==data['boards'][index]['id']
    assert slot.image.name==row['image'] and slot.show_background_image
    assert slot.display_depth=='BACK'
animation.frame_set(181)
assert display.current(animation) is None and not display.camera_slot(animation).show_background_image
animation.sb_ref_start=10
animation.frame_set(9);assert display.current(animation) is None
animation.frame_set(55);assert display.current(animation)['id']==data['boards'][1]['id']
animation.sb_ref_opacity=.62;animation.sb_ref_offset=(.1,-.05);animation.sb_ref_scale=.85
slot=display.camera_slot(animation)
assert abs(slot.alpha-.62)<.00001 and abs(slot.offset[0]-.1)<.00001
assert abs(slot.scale-.85)<.00001
animation.render.fps=24
animation.frame_set(56)
assert 'frame rate changed' in display.problem(animation)
assert display.current(animation) is None and not display.camera_slot(animation).show_background_image
animation.render.fps=30;animation.frame_set(55)
previous_payload=animation[display.CACHE];previous_camera_data=animation.camera.data
real_render=render.render_scene
def failed_render(*args,**kwargs): raise OSError('Injected render failure')
render.render_scene=failed_render
try:
    try: display.build(bpy.context,source,animation);raise AssertionError('Failed refresh published')
    except OSError: pass
finally: render.render_scene=real_render
assert animation[display.CACHE]==previous_payload and animation.camera.data==previous_camera_data
assert bpy.context.scene==animation and document(source).dumps()==before
assert not render.BUSY
animation.camera.data.lens=42
animation.camera.data.keyframe_insert(data_path='lens',frame=55)
assert bpy.ops.storyboard.toggle_reference()=={'FINISHED'}
assert not animation.sb_ref_enabled and animation.camera.data==original_data
assert animation.camera.data.lens==42, 'Disabling references discarded an animation camera lens edit'
assert animation.camera.data.animation_data is not None
assert not original_data.use_fake_user
assert len(original_data.background_images)==1
assert bpy.ops.storyboard.toggle_reference()=={'FINISHED'}
assert animation.sb_ref_enabled and display.current(animation)['name']=='Encounter'
assert animation.camera.data==original_data and len(original_data.background_images)==2
other=bpy.data.scenes.new('Independent camera user')
other.collection.objects.link(original_camera)
try:
    try: display.camera_base(animation);raise AssertionError('Shared scene camera accepted')
    except ValueError as exc: assert 'only to this animation scene' in str(exc)
finally: bpy.data.scenes.remove(other)
other_camera=bpy.data.objects.new('Independent camera data user',original_data)
try:
    try: display.camera_base(animation);raise AssertionError('Shared camera data accepted')
    except ValueError as exc: assert 'single-user' in str(exc)
finally: bpy.data.objects.remove(other_camera)
assert all(display.camera_slot(s) is None for s in bpy.data.scenes if s!=animation)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'references.blend'))
image_hashes={r['id']:hashlib.sha256(bpy.data.images[r['image']].packed_file.data).hexdigest() for r in data['boards']}
addon.unregister()
assert not hasattr(bpy.types.Scene,'sb_ref_source')
assert not any(getattr(fn,'__module__','').endswith('reference.display') for fn in bpy.app.handlers.frame_change_post)
addon.register()
assert display.current(animation)['name']=='Encounter'
assert display.camera_slot(animation).show_background_image
animation.sb_ref_mode='VIEWPORT'
assert display.camera_slot(animation) is None and len(original_data.background_images)==1
assert display.current(animation)['name']=='Encounter'
camera_less=bpy.data.scenes.new('No-camera overlay')
camera_less.render.fps=24
source.sb_ref_target=camera_less
bpy.context.window.scene=source
assert bpy.ops.storyboard.build_reference(launch=True,mode='VIEWPORT')=={'FINISHED'}
assert bpy.context.scene==camera_less and camera_less.camera is None
assert display.camera_slot(camera_less) is None
for frame,name in [(1,'Arrival'),(37,'Encounter'),(85,'Departure'),(145,None)]:
    camera_less.frame_set(frame)
    row=display.current(camera_less)
    assert (row['name'] if row else None)==name
camera_less.sb_ref_start=25
assert bpy.ops.storyboard.reference_range()=={'FINISHED'}
assert (camera_less.frame_start, camera_less.frame_end)==(25,168)
camera_less.sb_ref_opacity=.1
camera_less.keyframe_insert(data_path='sb_ref_opacity',frame=25)
camera_less.sb_ref_opacity=.8
camera_less.keyframe_insert(data_path='sb_ref_opacity',frame=85)
camera_less.frame_set(25); assert abs(camera_less.sb_ref_opacity-.1)<1e-5
camera_less.frame_set(85); assert abs(camera_less.sb_ref_opacity-.8)<1e-5
bpy.ops.wm.save_as_mainfile(filepath=str(out/'overlays.blend'))
bpy.ops.wm.open_mainfile(filepath=str(out/'overlays.blend'))
assert bpy.context.scene.sb_ref_mode=='VIEWPORT'
assert display.current(bpy.context.scene)['name']=='Encounter'
assert display.camera_slot(bpy.context.scene) is None
source_folder=out/'source';source_folder.rename(out/'source-unavailable')
(out/'reference.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,
 'cache_hashes':image_hashes,'source_unchanged':True,'host_fps_offset_boundaries':True,
 'packed_snapshots':True,'failed_refresh_retains_cache':True,'camera_restore':True,
 'user_background_preserved':True,'camera_lens_edits_preserved':True,'shared_cameras_rejected':True,
 'viewport_overlay_without_camera':True,'viewport_opacity_keyframes':True,'overlay_save_reopen':True,
 'disable_reenable':True,'saved_frame':55,
 'official_archive_install':bool(archive_sha),'archive_sha256':archive_sha},indent=2))
print('STORYBOARD_REFERENCE_PASS',bpy.app.version_string)
