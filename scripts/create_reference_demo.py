"""Build a self-contained animation/reference example with original fixture art."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import bpy
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.drawing.adapter import add_test_stroke
from storyboarder_workspace.reference import display


def prepare():
    addon.register()
    out=ROOT/'dist'/'reference-demo-source'
    target=bpy.context.scene
    target.name='Animation Reference Demo'
    target.render.fps=24
    target.render.resolution_x=1600;target.render.resolution_y=900
    target.frame_start=1;target.frame_end=144
    cube=bpy.data.objects.get('Cube')
    if cube:
        cube.scale=(.45,.45,.45)
        cube.location=(0,0,.1)
    bpy.ops.storyboard.import_scene(filepath=str(create_demo(out)))
    source=bpy.context.scene
    source.sb_ref_target=target
    add_test_stroke(bpy.context.object)
    bpy.ops.storyboard.build_reference(launch=True)
    target.sb_ref_opacity=.65
    target.frame_set(1)
    workspace=bpy.context.workspace
    workspace.name='Storyboard Reference'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_perspective='CAMERA'
            space.overlay.show_floor=False
            space.overlay.show_axis_x=False;space.overlay.show_axis_y=False
            space.shading.type='SOLID'
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'dist'/'Storyboard-Reference-Demo.blend'))
    return None


if bpy.app.background:
    prepare()
else:
    bpy.app.timers.register(prepare,first_interval=1)
