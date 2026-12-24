import textwrap
import bpy
from ..desk.playhead import playing
from ..host.workspace import document
from ..desk.ui import (SB_PT_timeline_cards, SB_PT_storyboard_transform,
                       SB_PT_scene_references, SB_PT_drawing_layers)
from .status import draw_status
from .handoff import draw_target

class SB_PT_boards(bpy.types.Panel):
    bl_label='Storyboard'; bl_idname='SB_PT_boards'
    bl_space_type='VIEW_3D'; bl_region_type='UI'; bl_category='Storyboard'
    def draw(self,context):
        layout=self.layout; scene=context.scene
        if scene.get('sb_preview'):
            layout.operator('storyboard.return_to_boards'); return
        if not scene.get('sb_document'):
            from ..desk.transform import source_for
            layout.label(text='Control a storyboard here')
            layout.prop(scene, 'sb_desk_source', text='')
            source = source_for(scene)
            if source:
                if not scene.sb_desk_source:
                    layout.label(text=source.name, icon='SCENE_DATA')
                layout.separator()
            layout.operator('storyboard.new',icon='ADD')
            layout.operator('storyboard.import_scene',icon='IMPORT'); return
        try: project=document(scene)
        except Exception as exc:
            layout.label(text=str(exc),icon='ERROR'); return
        layout.label(text=project.title)
        draw_status(layout,scene)
        row=layout.row(align=True); row.operator('storyboard.new',text='New'); row.operator('storyboard.import_scene',text='Import')
        layout.operator('storyboard.save',icon='FILE_TICK')
        layout.operator('storyboard.desk_open', text='Reopen Storyboard Deck', icon='WORKSPACE')
        box=layout.box()
        # A bounded list page keeps large imports usable without a giant sidebar.
        pos=next((i for i,b in enumerate(project.boards) if b.id==project.active_id),0)
        start=max(0,min(pos-3,len(project.boards)-8))
        for i,board in list(enumerate(project.boards))[start:start+8]:
            row=box.row(align=True)
            op=row.operator('storyboard.select',text=f'{i+1}. {board.name}',depress=board.id==project.active_id)
            op.board_id=board.id
            row.label(text=f'{board.duration_ms/1000:g}s')
        row=layout.row(align=True)
        if project.boards:
            row.operator('storyboard.select',text='Previous').board_id=project.boards[max(0,pos-1)].id
            row.operator('storyboard.select',text='Next').board_id=project.boards[min(len(project.boards)-1,pos+1)].id
        row=layout.row(align=True); row.operator('storyboard.add',text='Add',icon='ADD'); row.operator('storyboard.duplicate',text='Duplicate')
        delete = layout.row()
        delete.enabled = len(project.boards) > 1 and not playing(scene)
        delete.operator_context = 'INVOKE_DEFAULT'
        delete.operator('storyboard.desk_delete', text='Delete Entire Board', icon='TRASH')
        if project.active:
            from ..desk.ui import draw_ink_recovery
            draw_target(layout,scene,project)
            draw_ink_recovery(layout, scene, project)
            layout.operator('storyboard.paint',icon='GREASEPENCIL')
            row = layout.row(align=True)
            back = row.row(align=True)
            back.enabled = pos > 0
            back.operator('storyboard.move', text='Move Back').delta = -1
            forward = row.row(align=True)
            forward.enabled = pos + 1 < len(project.boards)
            forward.operator('storyboard.move', text='Move Forward').delta = 1
            layout.operator('storyboard.edit')
            for text in (project.active.notes,project.active.dialogue):
                for line in textwrap.wrap(text,36)[:4]: layout.label(text=line)
            for i,layer in enumerate(project.active.layers):
                if not bpy.data.images.get(layer.image):
                    layout.label(text='Missing image: '+layer.kind,icon='ERROR')
                    layout.operator('storyboard.relink',text='Relink '+layer.kind).layer_index=i
        capture=layout.box(); capture.label(text='Optional Camera Capture')
        capture.prop(scene,'sb_source_scene'); capture.prop(scene,'sb_source_camera'); capture.operator('storyboard.capture')
        layout.operator('storyboard.preview',icon='PLAY')
        from ..host.board_operators import draw_export_copy
        draw_export_copy(layout, context)
        if document(context.scene).source_path:
            layout.operator('storyboard.write_source_board', icon='FILE_TICK')
        for warning in project.warnings[:3]:
            for line in textwrap.wrap(warning,36): layout.label(text=line,icon='INFO')

class SB_PT_playback(bpy.types.Panel):
    bl_label='Storyboard Playback'; bl_idname='SB_PT_playback'
    bl_space_type='SEQUENCE_EDITOR'; bl_region_type='UI'; bl_category='Storyboard'
    @classmethod
    def poll(cls, context):
        from ..playback.workspace import active_preview

        return active_preview(context) is not None
    def draw(self,context):
        self.layout.label(text='Generated preview; rebuild after board edits.')
        self.layout.operator('storyboard.return_to_boards')

CLASSES = (SB_PT_timeline_cards, SB_PT_storyboard_transform, SB_PT_scene_references, SB_PT_drawing_layers,
           SB_PT_boards, SB_PT_playback)

def draw_preview_header(self, context):
    from ..playback.workspace import active_preview

    if active_preview(context) is not None:
        self.layout.operator('storyboard.return_to_boards', text='Return to Boards', icon='BACK')
