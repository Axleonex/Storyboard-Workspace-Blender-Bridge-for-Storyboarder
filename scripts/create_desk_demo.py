"""Build a separate original native desk demonstration without user-profile edits."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bpy
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.host.workspace import document, write_document, show_board
from storyboarder_workspace.drawing.adapter import add_test_stroke


def prepare():
    addon.register()
    from storyboarder_workspace.desk.workspace import open_desk
    from storyboarder_workspace.desk.filmstrip import refresh
    from storyboarder_workspace.desk.transfer import send
    evidence = ROOT / '.planning' / 'native-desk' / 'demo'
    evidence.mkdir(parents=True, exist_ok=True)
    source_path = create_demo(evidence / 'source')
    bpy.ops.storyboard.import_scene(filepath=str(source_path))
    scene = bpy.context.scene
    project = document(scene)
    project.title = 'Storyboarder Desk Demo'
    write_document(scene, project)
    add_test_stroke(bpy.context.object)
    open_desk(bpy.context)
    refresh(bpy.context)
    # Include packed world references in an independent scene for comparison.
    send(bpy.context, all_boards=True)
    reference_scene = bpy.context.scene
    reference_scene.name = '3D References - Trace Here'
    bpy.context.window.scene = scene
    project = document(scene)
    show_board(bpy.context, scene, project, project.boards[0].id)
    open_desk(bpy.context)
    guide = bpy.data.texts.new('START HERE - Storyboarder Desk')
    guide.write('Storyboarder Desk: Blender-only storyboard workspace\n\n'
                'Click a board in the bottom filmstrip to change the canvas.\n'
                'Use Draw / Erase and native brush settings in the Desk sidebar.\n'
                'Edit name, duration, notes and dialogue, then Apply board details.\n'
                'Refresh thumbnails after drawing. Save .blend embeds artwork.\n'
                'Build playback, Space to play, then Return to Boards.\n'
                'Send active/all boards creates independent world-space references.\n'
                'Trace this board creates separate native Grease Pencil ink.\n'
                '3D References - Trace Here already contains all three cards.\n'
                'The Storyboarder desktop app is not required.\n')
    target = ROOT / 'dist' / 'Storyboarder-Desk-Demo.blend'
    bpy.ops.storyboard.save(filepath=str(target))
    (evidence / 'demo.json').write_text(json.dumps({
        'status': 'PASS', 'blender': bpy.app.version_string,
        'addon': addon.bl_info['version'], 'file': str(target),
        'source_scene': scene.name, 'reference_scene': reference_scene.name,
        'boards': len(project.boards), 'human_tablet': 'PENDING',
    }, indent=2), encoding='utf-8')
    print('STORYBOARD_DESK_DEMO_READY', str(target), flush=True)


if __name__ == '__main__':
    if bpy.app.background:
        prepare()
    else:
        bpy.app.timers.register(prepare, first_interval=1)
