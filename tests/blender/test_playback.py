import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.host.workspace import document
from storyboarder_workspace.playback.projection import create_preview
from storyboarder_workspace.capture.render import render_export_boards,audio_files
from storyboarder_workspace.interchange.writer import export_project
from storyboarder_workspace.interchange.reader import read_project
addon.register()
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
source=create_demo(out/'source')
bpy.ops.storyboard.import_scene(filepath=str(source))
scene=bpy.context.scene;project=document(scene)
before=project.dumps()
preview=create_preview(bpy.context,scene,project)
editor=preview.sequence_editor
strips=getattr(editor,'strips',None)
if strips is None: strips=editor.sequences
assert len(strips)==4
assert preview.frame_end==144
image=next(s for s in strips if s.type=='IMAGE')
image.frame_final_duration+=10
assert document(scene).dumps()==before
rendered=render_export_boards(bpy.context,scene,project,out/'export-render')
export_path=export_project(project,out/'export',rendered,True,audio_files(project,out/'audio'))
reopened=read_project(export_path)
assert len(reopened.boards)==3
assert [b.duration_ms for b in reopened.boards]==[b.duration_ms for b in project.boards]
assert [b.notes for b in reopened.boards]==[b.notes for b in project.boards]
assert reopened.boards[1].dialogue=='We meet again.'
assert all(Path(l.path).is_file() for b in reopened.boards for l in b.layers)
# The background host can build the dedicated tab without an event loop switch.
workspace = bpy.context.window.workspace
view_area = next(area for area in bpy.context.screen.areas if area.type == 'VIEW_3D')
source_layout = tuple((area.as_pointer(), area.type) for area in bpy.context.screen.areas)
prior_binding = None
if hasattr(workspace, 'sequencer_scene'):
    prior_binding = bpy.data.scenes.new('Prior Sequencer Scene')
    workspace.sequencer_scene = prior_binding
scene.frame_set(10, subframe=.25)
with bpy.context.temp_override(area=view_area):
    assert bpy.ops.storyboard.preview() == {'FINISHED'}
tab, = [item for item in bpy.data.workspaces if item.get('sb_playback_tab')]
preview, = [item for item in bpy.data.scenes if item.get('sb_preview') == project.id]
assert tab != workspace and preview['sb_playback_origin'] == workspace
assert any(area.type == 'SEQUENCE_EDITOR' for screen in tab.screens for area in screen.areas)
assert tuple((area.as_pointer(), area.type) for area in workspace.screens[0].areas) == source_layout
assert bpy.context.scene == scene and scene.frame_current == 10 and scene.frame_subframe == .25
if prior_binding:
    assert workspace.sequencer_scene == prior_binding
    assert tab.sequencer_scene == preview
else:
    assert tab.use_pin_scene
assert document(scene).dumps()==before
(out/'outputs.json').write_text(json.dumps({'status':'PASS','blender':bpy.app.version_string,'strips':4,'end_frame':144,'strip_edits_do_not_modify_boards':True,'export_reimport':True,'actual_storyboarder_desktop':'PENDING'},indent=2))
print('STORYBOARD_OUTPUTS_PASS',bpy.app.version_string)
