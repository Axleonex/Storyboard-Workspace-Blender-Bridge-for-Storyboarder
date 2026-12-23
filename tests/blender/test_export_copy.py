"""Verify both the Blender command and its native folder action without starting a file manager."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
import storyboarder_workspace as addon
from scripts.create_demo import create_demo
from storyboarder_workspace.capture import render
from storyboarder_workspace.host.board_operators import _LAST_EXPORT, draw_export_copy
from storyboarder_workspace.host.workspace import document, write_document
from storyboarder_workspace.interchange.reader import read_project

addon.register()
parent = Path(sys.argv[sys.argv.index('--')+1]).resolve()
source = create_demo(parent/'original')
original = source.read_bytes()
assert bpy.ops.storyboard.import_scene(filepath=str(source)) == {'FINISHED'}
scene = bpy.context.scene
p = document(scene)
assert bpy.ops.storyboard.select(board_id=p.boards[1].id, seek_timeline=True) == {'FINISHED'}
before = scene.frame_current, document(scene).active_id
p = document(scene)


def export(directory=parent, acknowledge=True):
    return bpy.ops.storyboard.export_scene(directory=str(directory), acknowledge=acknowledge)


def blocked(error, **kwargs):
    with patch.object(render, 'render_export_boards', side_effect=AssertionError('render started')) as renderer:
        try:
            export(**kwargs)
        except RuntimeError as exc:
            assert error in str(exc), str(exc)
        else:
            raise AssertionError('Bad input was accepted')
        renderer.assert_not_called()


blocked('Flatten artwork', acknowledge=False)
blocked('folder', directory=source)
audio = p.boards[0].audio_path
p.boards[0].audio_path = 'unsupported.xyz'
write_document(scene, p)
blocked('unsupported audio format')
p.boards[0].audio_path = audio
write_document(scene, p)
assert p.id not in _LAST_EXPORT
assert not list(parent.glob('.sb-*'))
assert export() == {'FINISHED'}
first = _LAST_EXPORT[p.id]
assert first == parent/'demo-Export'/'demo-Export.storyboarder'
assert first.is_file()
previous = first.read_bytes()
assert export() == {'FINISHED'}
second = _LAST_EXPORT[p.id]
assert second == parent/'demo-Export-2'/'demo-Export-2.storyboarder'
assert first.read_bytes() == previous and source.read_bytes() == original
assert (scene.frame_current, document(scene).active_id) == before
assert len(read_project(second).boards) == 3
blocked('folder', directory=source)
assert _LAST_EXPORT[p.id] == second


class Recorder:
    def __init__(self):
        self.buttons = {}
        self.labels = []

    def box(self):
        return self

    def label(self, text, **kwargs):
        self.labels.append(text)

    def operator(self, name, **kwargs):
        self.buttons[name] = SimpleNamespace()
        return self.buttons[name]


layout = Recorder()
draw_export_copy(layout, SimpleNamespace(scene=scene, region=SimpleNamespace(width=400)))
assert second.name in layout.labels
assert Path(layout.buttons['wm.path_open'].filepath) == second.parent
assert 'filepath' in bpy.ops.wm.path_open.get_rna_type().properties
print('PASS early errors without renders, repeated exports, selection and Open Folder target')
