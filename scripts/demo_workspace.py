"""Create an original native demo; optionally run as Blender's GUI startup script."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.host.workspace import document,write_document,show_board
from storyboarder_workspace.drawing.adapter import add_test_stroke

def prepare():
    addon.register()
    out=Path(sys.argv[sys.argv.index('--')+1]).resolve() if '--' in sys.argv else ROOT/'dist'
    out.mkdir(parents=True,exist_ok=True)
    source=create_demo(out)
    bpy.ops.storyboard.import_scene(filepath=str(source))
    scene=bpy.context.scene;project=document(scene)
    project.title='Storyboard Workspace Demo';write_document(scene,project)
    add_test_stroke(bpy.context.object)
    for screen in [bpy.context.screen]:
        if not screen: continue
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_camera_zoom=0
    bpy.ops.storyboard.save(filepath=str(out/'Storyboard-Workspace-Demo.blend'))
    return None

if bpy.app.background: prepare()
else: bpy.app.timers.register(prepare,first_interval=1.0)
