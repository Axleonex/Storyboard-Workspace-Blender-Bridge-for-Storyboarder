"""Keep Sequencer playback in its own native workspace tab."""
from time import monotonic

import bpy
from bpy.app.handlers import persistent


TAB = 'sb_playback_tab'
ORIGIN = 'sb_playback_origin'
_PENDING = {}


def active_preview(context):
    scene = context.scene
    if scene and scene.get('sb_preview'):
        return scene
    workspace = context.workspace
    if workspace and (workspace.get(TAB) or (context.area and context.area.type == 'SEQUENCE_EDITOR')):
        scene = getattr(workspace, 'sequencer_scene', None)
        if scene and scene.get('sb_preview'):
            return scene
    return None


def _playback_workspace(context):
    existing = next((item for item in bpy.data.workspaces if item.get(TAB)), None)
    if existing is not None:
        return existing

    before = {item.as_pointer() for item in bpy.data.workspaces}
    if bpy.ops.workspace.duplicate() != {'FINISHED'}:
        raise ValueError('Blender could not create the Storyboard Playback tab')
    created = [item for item in bpy.data.workspaces if item.as_pointer() not in before]
    if len(created) != 1 or not created[0].screens:
        raise ValueError('Blender could not find the new Storyboard Playback layout')
    workspace = created[0]
    workspace.name = 'Storyboard Playback'
    for key in ('sb_workspace', 'sb_desk', 'sb_desk_sized', 'sb_desk_layout_version', 'sb_desk_layout_error'):
        workspace.pop(key, None)
    screen = workspace.screens[0]
    area = max(screen.areas, key=lambda item: item.width * item.height)
    with context.temp_override(window=context.window, screen=screen, area=area):
        area.type = 'SEQUENCE_EDITOR'
        area.spaces.active.view_type = 'SEQUENCER_PREVIEW'
    workspace[TAB] = True
    return workspace


def _finish_switches():
    for key, (window, previous, workspace, scene, deadline) in list(_PENDING.items()):
        try:
            current = window.workspace
            if current == workspace:
                if window.scene != scene:
                    window.scene = scene
            elif current == previous and monotonic() < deadline:
                continue
        except ReferenceError:
            pass
        _PENDING.pop(key, None)
    return .05 if _PENDING else None


def _switch_workspace(window, workspace, scene=None):
    key = window.as_pointer()
    _PENDING.pop(key, None)
    previous = window.workspace
    window.workspace = workspace
    if scene is None:
        return
    if window.workspace == workspace:
        if window.scene != scene:
            window.scene = scene
    elif not bpy.app.background:
        # The workspace setter posts a native switch for the next event loop.
        _PENDING[key] = (window, previous, workspace, scene, monotonic() + 2)
        if not bpy.app.timers.is_registered(_finish_switches):
            bpy.app.timers.register(_finish_switches, first_interval=.05)


def open_preview(context, preview):
    preview[ORIGIN] = context.workspace
    workspace = _playback_workspace(context)
    if hasattr(workspace, 'sequencer_scene'):
        workspace.use_pin_scene = False
        workspace.sequencer_scene = preview
        if getattr(workspace, 'use_scene_time_sync', False):
            workspace.use_scene_time_sync = False
        _switch_workspace(context.window, workspace)
    else:
        # Earlier Blender releases use the workspace's pinned scene for the VSE.
        workspace.use_pin_scene = True
        _switch_workspace(context.window, workspace, preview)


def return_to_origin(context, preview, scene):
    if ORIGIN not in preview:
        return False
    workspace = preview.get(ORIGIN)
    if workspace is None:
        workspace = next((item for item in bpy.data.workspaces if not item.get(TAB)
                          and any(area.type == 'VIEW_3D' for screen in item.screens for area in screen.areas)), None)
    if workspace is None:
        raise ValueError('Open a workspace with a 3D View to return to the storyboard')
    _switch_workspace(context.window, workspace, scene)
    return True


@persistent
def _cancel_switches(_unused=None):
    _PENDING.clear()
    if bpy.app.timers.is_registered(_finish_switches):
        bpy.app.timers.unregister(_finish_switches)


def register():
    bpy.app.handlers.load_pre.append(_cancel_switches)


def unregister():
    bpy.app.handlers.load_pre.remove(_cancel_switches)
    _cancel_switches()
