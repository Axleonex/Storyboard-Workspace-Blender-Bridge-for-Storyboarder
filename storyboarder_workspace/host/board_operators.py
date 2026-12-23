from pathlib import Path
import tempfile
import textwrap
import bpy
from bpy.props import StringProperty, IntProperty, FloatProperty, BoolProperty, EnumProperty
from bpy_extras.io_utils import ImportHelper
from ..domain.model import Project
from ..interchange.reader import read_project
from ..interchange.writer import copy_destination, export_project, validate_export
from ..interchange.compatibility import loss_report
from ..drawing.adapter import new_drawing, duplicate_drawing
from ..persistence import save
from .workspace import (document, write_document, create_scene, ensure_workspace,
                        show_board, rebuild_raster, packed_image, assert_target)

def fail(operator, exc):
    operator.report({'ERROR'}, str(exc)); return {'CANCELLED'}

class StoryboardPoll:
    @classmethod
    def poll(cls, context):
        return bool(context.scene and context.scene.get('sb_document'))

class SB_OT_new(bpy.types.Operator):
    bl_idname = 'storyboard.new'; bl_label = 'New Storyboard'; bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        try:
            project = Project(); project.add('Board 1')
            scene = create_scene(context, project)
            ensure_workspace(context); context.window.scene = scene
            show_board(context, scene, project, project.active_id)
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)

class SB_OT_import(bpy.types.Operator, ImportHelper):
    bl_idname = 'storyboard.import_scene'; bl_label = 'Import Storyboarder Scene'; bl_options = {'REGISTER','UNDO'}
    filename_ext = '.storyboarder'
    filter_glob: StringProperty(default='*.storyboarder', options={'HIDDEN'})
    def execute(self, context):
        try:
            project = read_project(self.filepath)
            scene = create_scene(context, project)
            ensure_workspace(context); context.window.scene = scene
            show_board(context, scene, project, project.active_id)
            self.report({'INFO'}, f'{len(project.boards)} boards imported; source files retained')
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)

class SB_OT_workspace(bpy.types.Operator):
    bl_idname = 'storyboard.workspace'; bl_label = 'Open Storyboard Workspace'
    def execute(self, context):
        scene = context.scene
        ensure_workspace(context)
        if scene.get('sb_document'):
            context.window.scene = scene
            project = document(scene)
            show_board(context, scene, project, project.active_id, allow_missing_ink=True)
        return {'FINISHED'}

class SB_OT_select(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.select'; bl_label = 'Select Board'
    board_id: StringProperty()
    seek_timeline: BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})
    def execute(self, context):
        try:
            scene = context.scene
            show_board(context, scene, document(scene), self.board_id, seek_timeline=self.seek_timeline,
                       allow_missing_ink=True)
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)

class SB_OT_add(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.add'; bl_label = 'Add Board'; bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        try:
            project = document(context.scene); board = project.add(f'Board {len(project.boards)+1}')
            new_drawing(context.scene, project, board)
            show_board(context, context.scene, project, board.id)
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)

class SB_OT_duplicate(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.duplicate'; bl_label = 'Duplicate Board'; bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        try:
            project = document(context.scene); original = project.active
            if original is None:
                raise ValueError('Select a board first')
            clone = project.duplicate(original.id)
            duplicate_drawing(context.scene, project, original, clone)
            # Raster references are copied into independent native image datablocks.
            for layer in clone.layers:
                image = bpy.data.images.get(layer.image)
                if image:
                    copied = image.copy(); copied.use_fake_user = True
                    if copied.source != 'GENERATED': copied.pack()
                    layer.image = copied.name
            rebuild_raster(context.scene, project, clone)
            show_board(context, context.scene, project, clone.id)
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)

class SB_OT_move(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.move'; bl_label = 'Move Board'; bl_options = {'REGISTER','UNDO'}
    bl_description = 'Move the selected board in the Timeline and jump to its new start frame'
    delta: IntProperty(default=1)
    def execute(self, context):
        from ..reference.display import tag_redraw

        try:
            scene = context.scene
            project = document(scene)
            project.move(project.active_id, self.delta)
            show_board(context, scene, project, project.active_id, seek_timeline=True, allow_missing_ink=True)
            tag_redraw()
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)

class SB_OT_edit(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.edit'; bl_label = 'Board Details'; bl_options = {'REGISTER','UNDO'}
    name: StringProperty(name='Name')
    duration_ms: FloatProperty(name='Duration (ms)', default=2000,min=0,max=86400000)
    notes: StringProperty(name='Notes')
    dialogue: StringProperty(name='Dialogue')
    def invoke(self, context, event):
        board = document(context.scene).active
        if board is None: return {'CANCELLED'}
        self.name=board.name; self.duration_ms=board.duration_ms; self.notes=board.notes; self.dialogue=board.dialogue
        return context.window_manager.invoke_props_dialog(self,width=420)
    def execute(self, context):
        try:
            project=document(context.scene); board=project.active
            board.name=self.name; board.duration_ms=self.duration_ms; board.notes=self.notes; board.dialogue=self.dialogue
            project.revision += 1
            write_document(context.scene, project)
            from ..desk.operators import sync_details
            sync_details(context.scene, project=project)
            return {'FINISHED'}
        except Exception as exc: return fail(self,exc)

class SB_OT_paint(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.paint'; bl_label = 'Draw on Active Board'
    bl_description = "Activate Blender's native Grease Pencil Draw tool for the selected board"
    bl_options = {'REGISTER', 'UNDO'}
    def execute(self, context):
        try:
            from ..desk.operators import activate_board_tool
            activate_board_tool(context, 'DRAW')
            return {'FINISHED'}
        except Exception as exc: return fail(self,exc)

class SB_OT_save(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.save'; bl_label = 'Save Storyboard .blend'
    filepath: StringProperty(subtype='FILE_PATH')
    def invoke(self, context, event):
        self.filepath = bpy.data.filepath
        if self.filepath: return self.execute(context)
        self.filepath = 'Storyboard.blend'; context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}
    def execute(self, context):
        try:
            save.validate_art(context.scene)
            path = bpy.path.ensure_ext(self.filepath or bpy.data.filepath, '.blend')
            if not path or path == '.blend': raise ValueError('Choose a .blend file')
            result = bpy.ops.wm.save_as_mainfile(filepath=path)
            if result != {'FINISHED'}: raise ValueError('Blender did not finish saving')
            return {'FINISHED'}
        except Exception as exc: return fail(self,exc)

class SB_OT_relink(StoryboardPoll, bpy.types.Operator, ImportHelper):
    bl_idname = 'storyboard.relink'; bl_label = 'Relink Active Board Image'; bl_options = {'REGISTER','UNDO'}
    filter_glob: StringProperty(default='*.png;*.jpg;*.jpeg;*.webp',options={'HIDDEN'})
    layer_index: IntProperty(default=0,min=0)
    def execute(self, context):
        try:
            project=document(context.scene); board=project.active
            if not board or self.layer_index>=len(board.layers): raise ValueError('No matching image link')
            image=packed_image(self.filepath)
            board.layers[self.layer_index].path=str(Path(self.filepath).resolve())
            board.layers[self.layer_index].image=image.name
            project.revision+=1; rebuild_raster(context.scene,project,board)
            write_document(context.scene,project); return {'FINISHED'}
        except Exception as exc: return fail(self,exc)

class SB_OT_preview(StoryboardPoll,bpy.types.Operator):
    bl_idname='storyboard.preview'; bl_label='Build Playback'
    bl_options = {'REGISTER', 'UNDO'}
    def execute(self,context):
        try:
            from ..desk.playhead import clear_scrub
            from ..playback.projection import create_preview
            from ..playback.workspace import open_preview

            scene = context.scene
            save.validate_art(scene)
            frame = scene.frame_current
            subframe = scene.frame_subframe
            try:
                preview = create_preview(context, scene, document(scene))
            finally:
                if (scene.frame_current, scene.frame_subframe) != (frame, subframe):
                    scene.frame_set(frame, subframe=subframe)
                    clear_scrub(scene)
            open_preview(context, preview)
            self.report({'INFO'}, 'Playback built in the Storyboard Playback tab')
            return {'FINISHED'}
        except Exception as exc: return fail(self,exc)

class SB_OT_return(bpy.types.Operator):
    bl_idname='storyboard.return_to_boards'; bl_label='Return to Boards'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from ..desk.workspace import canvas_area
        from ..playback.projection import restore_preview_editors
        from ..playback.workspace import active_preview, return_to_origin

        try:
            preview = active_preview(context)
            if preview is None:
                raise ValueError('Open the storyboard playback scene first')
            scene = bpy.data.scenes.get(preview.get('sb_source_scene', ''))
            if scene is None:
                raise ValueError('Source storyboard scene is missing')
            project = document(scene)
            if context.screen.is_animation_playing:
                bpy.ops.screen.animation_cancel(restore_frame=False)
            if return_to_origin(context, preview, scene):
                return {'FINISHED'}
            context.window.scene = scene
            restore_preview_editors(context, preview)
            if canvas_area(context) is None:
                ensure_workspace(context)
                context.window.scene = scene
            show_board(context, scene, project, project.active_id, allow_missing_ink=True)
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)

# Session-only results. Avoid writing an absolute export path into the .blend.
_LAST_EXPORT = {}


def draw_export_copy(layout, context):
    layout.operator('storyboard.export_scene', text='Export Storyboarder Copy', icon='EXPORT')
    path = _LAST_EXPORT.get(context.scene.get('sb_project'))
    if path:
        box = layout.box()
        box.label(text='Last export', icon='FILE_TICK')
        for line in textwrap.wrap(path.name, max(14, int(context.region.width / 8) - 4)):
            box.label(text=line)
        box.operator('wm.path_open', text='Open Folder', icon='FILE_FOLDER').filepath = str(path.parent)


def _export_complete(context, path):
    def draw(menu, _context):
        for line in textwrap.wrap(str(path), 55):
            menu.layout.label(text=line)
        menu.layout.operator('wm.path_open', text='Open Folder', icon='FILE_FOLDER').filepath = str(path.parent)

    if not bpy.app.background and context.window:
        context.window_manager.popup_menu(draw, title='Storyboarder copy saved', icon='FILE_TICK')


class SB_OT_export(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.export_scene'
    bl_label = 'Export Storyboarder Copy'
    bl_description = 'Create a separate Storyboarder project in a new subfolder without replacing any existing files'
    directory: StringProperty(name='Destination Folder', subtype='DIR_PATH')
    acknowledge: BoolProperty(
        name='Flatten artwork and omit unsupported source data',
        description='Combine each board into one image and leave unsupported fields out of the copy. Originals stay intact',
        default=False, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def draw(self, context):
        self.layout.label(text='Choose a folder for your copy.')
        self.layout.label(text='A new project subfolder will be created.')
        self.layout.prop(self, 'acknowledge')
        for loss in loss_report(document(context.scene))[:8]:
            self.layout.label(text=loss)

    def execute(self, context):
        from ..capture.render import render_export_boards, audio_files
        from ..desk.playhead import clear_scrub, playing

        scene = context.scene
        try:
            project = document(scene)
            if playing(scene) or (context.screen and context.screen.is_animation_playing):
                raise ValueError('Pause playback before exporting')
            if not self.directory:
                raise ValueError('Choose a destination folder')
            if not scene.camera or scene.camera.name not in scene.objects:
                raise ValueError('Restore the storyboard camera before exporting')
            dest = copy_destination(project, bpy.path.abspath(self.directory))
            save.validate_art(scene)
            # Check the actual packed audio and write access on the target drive
            # before incurring the cost of rendering every board.
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='.sb-check-', dir=dest.parent) as folder:
                audio = audio_files(project, Path(folder) / 'audio')
                validate_export(project, dest, self.acknowledge, audio)
                frame = scene.frame_current, scene.frame_subframe
                try:
                    rendered = render_export_boards(context, scene, project, folder)
                finally:
                    if (scene.frame_current, scene.frame_subframe) != frame:
                        scene.frame_set(frame[0], subframe=frame[1])
                        clear_scrub(scene)
                path = Path(export_project(project, dest, rendered, self.acknowledge, audio))
        except Exception as exc:
            return fail(self, exc)

        _LAST_EXPORT[project.id] = path
        self.report({'INFO'}, f'Storyboarder copy saved: {path}')
        _export_complete(context, path)
        return {'FINISHED'}


def _conflict_choice(label):
    return EnumProperty(name=label, options={'SKIP_SAVE'}, default='ASK', items=[
        ('ASK', 'Choose...', 'Select the version to keep before saving'),
        ('BLENDER', 'Blender', 'Replace this field in Storyboarder with the Blender version'),
        ('STORYBOARDER', 'Storyboarder', 'Keep this field from the original file'),
    ])


def _board_for_save(scene):
    """Stage text in a detached document. Cancel and failed writes leave drafts intact."""
    from ..desk.operators import _board_text
    project = document(scene)
    board = project.active
    if board is None:
        raise ValueError('Select a board before saving')
    fields = _board_text(scene, project, board)
    if board.notes != fields['notes'] or board.dialogue != fields['dialogue']:
        board.notes, board.dialogue = fields['notes'], fields['dialogue']
        project.revision += 1
    return project


class SB_OT_write_source(StoryboardPoll, bpy.types.Operator):
    bl_idname = 'storyboard.write_source_board'
    bl_label = 'Save Board to Storyboarder'
    bl_description = 'Save this board\'s artwork, Notes and Dialogue to the original project'
    confirmed: BoolProperty(name='The original project is closed in Storyboarder', default=False,
                            options={'SKIP_SAVE'})
    board_id: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    review_token: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    artwork: _conflict_choice('Artwork')
    notes: _conflict_choice('Notes')
    dialogue: _conflict_choice('Dialogue')

    def invoke(self, context, _event):
        from ..interchange.writeback import review
        try:
            project = _board_for_save(context.scene)
            preview = review(project)
            self.board_id = project.active_id
            self.review_token = preview.token
            self.confirmed = False
            self.artwork = self.notes = self.dialogue = 'ASK'
            self.conflicts = preview.conflicts
            self.remote = preview.item
            return context.window_manager.invoke_props_dialog(self, width=500)
        except Exception as exc:
            return fail(self, exc)

    def draw(self, context):
        project = _board_for_save(context.scene)
        layout = self.layout
        layout.label(text=f'{project.active.name} in {Path(project.source_path).name}')
        layout.label(text='Save artwork as one Fill layer and apply current Notes and Dialogue.')
        layout.label(text='Earlier artwork files and a project backup are retained.')
        for key in self.conflicts:
            box = layout.box()
            if key == 'artwork':
                box.label(text='Artwork changed in Storyboarder. Choose which to keep.', icon='ERROR')
                box.label(text='Keeping Storyboarder artwork leaves your Blender drawing intact.')
            else:
                box.label(text=f'{key.title()} changed in both apps. Choose which to keep.', icon='ERROR')
                for label, value in [('Blender', getattr(project.active, key)),
                                     ('Storyboarder', self.remote.get(key))]:
                    box.label(text=f"{label}: {value or '(empty)'}")
                box.label(text='The chosen text will appear in both apps.')
            box.prop(self, key)
        layout.prop(self, 'confirmed')

    def execute(self, context):
        from ..capture.render import render_export_boards
        from ..desk.operators import sync_details
        from ..interchange.writeback import review, save_board
        try:
            if not self.confirmed:
                raise ValueError('Close the original project in Storyboarder before saving')
            scene = context.scene
            project = _board_for_save(scene)
            if self.board_id != project.active_id:
                raise ValueError('Board selection changed. Open Save Board to Storyboarder again')
            preview = review(project)
            choices = {key: getattr(self, key) for key in preview.conflicts}
            preview.check(choices, self.review_token)
            keep_art = choices.get('artwork') == 'STORYBOARDER'
            with tempfile.TemporaryDirectory(prefix='storyboard-write-') as folder:
                image = None
                if not keep_art:
                    assert_target(context, scene, project)
                    save.validate_art(scene)
                    # Rendering temporarily selects cards. Do not expose staged edits until success.
                    images = render_export_boards(context, scene, document(scene), folder, board_id=self.board_id)
                    image = images[self.board_id]
                save_board(project, image, choices=choices, token=preview.token)
            write_document(scene, project)
            sync_details(scene, project=project)
            message = 'Kept Storyboarder artwork. Text synced.' if keep_art else 'Artwork, Notes and Dialogue saved.'
            self.report({'INFO'}, message + ' Reopen the project in Storyboarder.')
            return {'FINISHED'}
        except Exception as exc:
            return fail(self, exc)


CLASSES=(SB_OT_new,SB_OT_import,SB_OT_workspace,SB_OT_select,SB_OT_add,SB_OT_duplicate,SB_OT_move,SB_OT_edit,SB_OT_paint,SB_OT_save,SB_OT_relink,SB_OT_preview,SB_OT_return,SB_OT_export,SB_OT_write_source)

def register():
    from ..ui.boards import CLASSES as PANELS,draw_preview_header
    from ..capture.operators import SB_OT_capture,register_properties
    from ..playback import workspace as playback_workspace
    for cls in CLASSES+(SB_OT_capture,)+PANELS: bpy.utils.register_class(cls)
    register_properties(); save.register()
    playback_workspace.register()
    bpy.types.SEQUENCER_HT_header.prepend(draw_preview_header)
    from ..reference.operators import register as reference_register
    reference_register()
    bpy.types.SB_PT_boards.append(_draw_reference_launch)


def _draw_reference_launch(self,context):
    if context.scene.get('sb_document'):
        from ..reference.ui import draw_launch
        draw_launch(self.layout,context.scene)

def unregister():
    _LAST_EXPORT.clear()
    from ..ui.boards import CLASSES as PANELS,draw_preview_header
    from ..capture.operators import SB_OT_capture,unregister_properties
    from ..playback import workspace as playback_workspace
    bpy.types.SB_PT_boards.remove(_draw_reference_launch)
    from ..reference.operators import unregister as reference_unregister
    reference_unregister()
    bpy.types.SEQUENCER_HT_header.remove(draw_preview_header)
    playback_workspace.unregister()
    save.unregister(); unregister_properties()
    for cls in reversed(CLASSES+(SB_OT_capture,)+PANELS): bpy.utils.unregister_class(cls)
