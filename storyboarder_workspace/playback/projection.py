"""Disposable VSE projection. Strip edits never alter board identity or timing."""
from pathlib import Path
import bpy
from .timing import boundaries, rate
from ..capture.render import render_boards, audio_files


def restore_preview_editors(context, preview):
    """Restore editors used by files that built playback in the drawing tab."""
    workspace = bpy.data.workspaces.get(preview.get('sb_playback_workspace', '')) or context.workspace
    if getattr(workspace, 'sequencer_scene', None) == preview:
        workspace.sequencer_scene = bpy.data.scenes.get(preview.get('sb_playback_previous_sequence', ''))

    screen = bpy.data.screens.get(preview.get('sb_playback_screen', ''))
    area = None
    if screen:
        saved_area = preview.get('sb_playback_area')
        area = next((candidate for candidate in screen.areas
                     if str(candidate.as_pointer()) == saved_area), None)
    changed_viewport = preview.get('sb_playback_area') or not preview.get('sb_playback_workspace')
    if changed_viewport and area is None and context.area and context.area.type == 'SEQUENCE_EDITOR':
        # Older playback scenes and files reopened in a fresh Blender session.
        area = context.area
    if area and area.type == 'SEQUENCE_EDITOR':
        area.type = 'VIEW_3D'


def create_preview(context, scene, project):
    folder = Path(bpy.app.tempdir).resolve()/'storyboard-playback'/project.id
    rendered = render_boards(context, scene, project, folder)
    audio = audio_files(project, folder/'audio')
    # Build a new projection first, then discard only the previous owned projection.
    preview = bpy.data.scenes.new('Playback · ' + project.title)
    preview['sb_preview'] = project.id
    preview['sb_source_scene'] = scene.name
    fps = rate(project.fps)
    preview.render.fps = round(float(fps))
    preview.render.fps_base = preview.render.fps / float(fps)
    preview.render.resolution_x = 960; preview.render.resolution_y = round(960/project.aspect)
    preview.render.resolution_percentage = 100
    preview.view_settings.view_transform = 'Standard'
    preview.view_settings.look = 'None'
    editor = preview.sequence_editor_create()
    strips = getattr(editor, 'strips', None)
    if strips is None:
        strips = editor.sequences
    total = 1
    audio_ends = []
    try:
        for board_id, start, end in boundaries(project, include_audio=False):
            board = next(b for b in project.boards if b.id == board_id)
            total = max(total, end)
            if end > start:
                strip = strips.new_image(board.name, rendered[board_id], channel=1, frame_start=start)
                strip.frame_final_duration = end-start
                strip['sb_board'] = board_id
            if board_id in audio:
                track = next((i for i, track_end in enumerate(audio_ends) if track_end <= start), len(audio_ends))
                if track == len(audio_ends):
                    audio_ends.append(0)
                sound = strips.new_sound('Audio '+board.name, audio[board_id], channel=track+2, frame_start=start)
                audio_ends[track] = start + sound.frame_final_duration
                total = max(total, audio_ends[track])
                sound['sb_board'] = board_id
        preview.frame_start = 1; preview.frame_end = max(1,total-1)
    except Exception:
        bpy.data.scenes.remove(preview)
        raise
    for old in list(bpy.data.scenes):
        if old != preview and old.get('sb_preview') == project.id:
            bpy.data.scenes.remove(old)
    return preview
