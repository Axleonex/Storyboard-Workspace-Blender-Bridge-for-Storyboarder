"""Check Board panel rows across cuts without changing the editable board."""
from pathlib import Path
from types import SimpleNamespace
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import storyboarder_workspace as addon
from storyboarder_workspace.desk import operators, playhead, ui
from storyboarder_workspace.host.workspace import document, write_document


class PanelRows:
    """Record fields requested by the actual panel and read their native RNA values."""
    def __init__(self, parent=None):
        self.fields = {} if parent is None else parent.fields
        self.enabled = True

    def column(self, **kwargs):
        return PanelRows(self)

    row = column

    def prop(self, obj, key, **kwargs):
        name = kwargs.get('text') or obj.bl_rna.properties[key].name
        self.fields[name] = (getattr(obj, key), self.enabled)

    def operator(self, *args, **kwargs):
        return SimpleNamespace()

    def label(self, **kwargs):
        assert kwargs.get('icon') != 'ERROR', kwargs

    def separator(self):
        pass


def panel():
    layout = PanelRows()
    ui.SB_PT_desk_details.draw(SimpleNamespace(layout=layout), bpy.context)
    return layout.fields


addon.register()
assert bpy.ops.storyboard.new() == {'FINISHED'}
scene = bpy.context.scene
for _ in range(2):
    assert bpy.ops.storyboard.add() == {'FINISHED'}
project = document(scene)
first, second, third = project.boards
first.name, first.notes, first.dialogue = '3A', 'Original', 'Start'
second.name, second.notes, second.dialogue = '3B', 'Look up', 'Over here'
third.name, third.notes, third.dialogue = '3C', '', ''
for index, board in enumerate(project.boards, 1):
    board.duration_ms = 1000 * index
write_document(scene, project)
operators.sync_details(scene, force=True, project=project)
marks = playhead.update_range(scene, project)
assert bpy.ops.storyboard.select(board_id=second.id) == {'FINISHED'}
scene.sb_desk_dialogue = 'Unapplied dialogue'
assert bpy.ops.storyboard.select(board_id=first.id) == {'FINISHED'}
scene.sb_desk_notes = 'Space'
scene.sb_desk_name = '3A draft'
text = bpy.data.texts[scene['sb_document']]
before = text.as_string()
drafts = dict(operators.TEXT_DRAFTS)
assert panel()['Notes'] == ('Space', True)
playhead.started(scene)
for index in (0, 1, 2, 0, 1):
    board_id, start, end = marks[index]
    scene.frame_set(start)
    playhead.apply_pending()
    operators._details_tick()
    assert playhead.active(scene) == board_id
    fields = panel()
    assert 'Notes' in fields and 'Dialogue' in fields, (index, fields)
    assert fields['Notes'] == (('Space', 'Look up', '')[index], False)
    assert fields['Dialogue'] == (('Start', 'Unapplied dialogue', '')[index], False)
    assert fields['Name'] == (('3A draft', '3B', '3C')[index], False), (index, fields, drafts)
    assert fields['Seconds'] == (index + 1, False)
    assert fields['Frames'] == (end - start, False)
    assert scene.sb_desk_notes == 'Space' and scene.sb_desk_dialogue == 'Start'
    assert operators.TEXT_DRAFTS == drafts and document(scene).active_id == first.id
    assert text.as_string() == before
playhead.stopped(scene)
playhead.apply_pending()
assert scene.frame_current == marks[1][1]
assert panel()['Dialogue'] == ('Unapplied dialogue', True)
scene.frame_set(1)
playhead.apply_pending()
assert panel()['Notes'] == ('Space', True)
assert text.as_string() == before
print('STORYBOARD_PLAYBACK_DETAILS_PASS', bpy.app.version_string)
