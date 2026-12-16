"""The storyboard desk uses ordinary Blender editors and native pen input."""
import bpy


def is_desk(context):
    return bool(context.workspace and context.workspace.get('sb_desk'))


def canvas_area(context):
    areas = [area for area in context.screen.areas if area.type == 'VIEW_3D'] if context.screen else []
    return max(areas, key=lambda area: area.width * area.height, default=None)


def filmstrip_area(context):
    if not is_desk(context) or not context.screen:
        return None
    areas = [area for area in context.screen.areas if area.type == 'DOPESHEET_EDITOR' and area.ui_type == 'TIMELINE']
    return min(areas, key=lambda area: (area.y, -area.width), default=None)


def canvas_override(context):
    area = canvas_area(context)
    if area is None:
        raise ValueError('Open Storyboard Desk to restore the drawing canvas')
    region = next((region for region in area.regions if region.type == 'WINDOW'), None)
    if region is None:
        raise ValueError('The drawing canvas is not ready. Reopen Storyboard Desk')
    return context.temp_override(area=area, region=region)


def fit_canvas(context):
    area = canvas_area(context)
    if area is None:
        raise ValueError('Open Storyboard Desk to restore the drawing canvas')
    space = area.spaces.active
    if context.scene.camera:
        space.region_3d.view_perspective = 'CAMERA'
        space.region_3d.view_camera_offset = (0, 0)
        space.region_3d.view_camera_zoom = 0
    else:
        from mathutils import Quaternion
        space.region_3d.view_rotation = Quaternion((1, 0, 0, 0))
        space.region_3d.view_perspective = 'ORTHO'
        space.region_3d.view_distance = 10
    area.tag_redraw()


def _configure_canvas(area):
    space = area.spaces.active
    space.show_region_toolbar = True
    space.show_region_ui = True
    space.show_region_tool_header = True
    if getattr(space, 'show_region_asset_shelf', False):
        with bpy.context.temp_override(area=area):
            bpy.ops.screen.region_toggle(region_type='ASSET_SHELF')
    space.overlay.show_overlays = True
    space.overlay.show_floor = False
    space.overlay.show_axis_x = False
    space.overlay.show_axis_y = False
    space.overlay.show_cursor = False
    space.shading.type = 'MATERIAL'
    space.shading.use_scene_world = True
    space.shading.use_scene_lights = True
    space.shading.background_type = 'WORLD'
    space.region_3d.view_perspective = 'CAMERA'
    space.region_3d.view_camera_zoom = 0
    area.tag_redraw()

# Native screen operations and workspace selection complete on subsequent event
# loop ticks. Keep their jobs local to the exact owned window/workspace.
_LAYOUT_JOBS = {}
_LAYOUT_VERSION = 1


def _horizontal_pair(areas):
    """Return distinct full-width bottom/top editors, or no usable split."""
    areas = list(areas)
    if len(areas) != 2:
        return None
    bottom, top = sorted(areas, key=lambda area: area.y)
    if (bottom == top or top.y <= bottom.y
            or abs(bottom.x-top.x) > 4 or abs(bottom.width-top.width) > 4
            or abs(bottom.y+bottom.height-top.y) > 4):
        return None
    return bottom, top


def _existing_split(context):
    pair = _horizontal_pair(context.screen.areas)
    if pair is None:
        return None
    strip, canvas = pair
    if strip.type != 'DOPESHEET_EDITOR' or strip.ui_type != 'TIMELINE' or canvas.type != 'VIEW_3D':
        return None
    return pair


def layout_ready(context):
    if not is_desk(context) or not context.screen:
        return False
    pair = _existing_split(context)
    return bool(pair and pair[0].height >= 140 and pair[1].height > pair[0].height)


def _join_once(context):
    areas = list(context.screen.areas)
    pairs = []
    for source in areas:
        for target in areas:
            if source == target:
                continue
            horizontal = (abs(source.y-target.y) <= 4 and abs(source.height-target.height) <= 4
                          and min(abs(source.x+source.width-target.x), abs(target.x+target.width-source.x)) <= 4)
            vertical = (abs(source.x-target.x) <= 4 and abs(source.width-target.width) <= 4
                        and min(abs(source.y+source.height-target.y), abs(target.y+target.height-source.y)) <= 4)
            if horizontal or vertical:
                pairs.append(((source.type == 'VIEW_3D', source.width*source.height), source, target))
    if not pairs:
        raise ValueError('Desk editors could not be joined. Reopen Storyboard Desk.')
    _, source, target = max(pairs, key=lambda item: item[0])
    join = bpy.ops.screen.area_join
    if 'source_xy' in join.get_rna_type().properties:
        with context.temp_override(area=source):
            result = join(
                source_xy=(source.x+source.width//2, source.y+source.height//2),
                target_xy=(target.x+target.width//2, target.y+target.height//2))
    else:
        # The older join takes a shared border coordinate and can choose either
        # editor to keep. Closing the target preserves the intended canvas.
        with context.temp_override(area=target):
            result = bpy.ops.screen.area_close()
    if result != {'FINISHED'}:
        raise ValueError('Blender could not join the Desk editors')


def _prepare(context, scene):
    for area in context.screen.areas:
        if area.type == 'VIEW_3D':
            _configure_canvas(area)
            for region in area.regions:
                if region.type == 'UI':
                    try:
                        region.active_panel_category = 'Desk'
                    except (AttributeError, TypeError, ValueError):
                        pass
        elif area.type == 'DOPESHEET_EDITOR' and area.ui_type == 'TIMELINE':
            area.spaces.active.show_region_ui = False
            area.spaces.active.show_region_channels = False
    if scene.get('sb_document') and scene.camera:
        scene.camera.data.show_passepartout = True
        scene.camera.data.passepartout_alpha = .92
    if canvas_area(context):
        fit_canvas(context)


def _layout_tick():
    for key, job in list(_LAYOUT_JOBS.items()):
        desk = None
        try:
            window = next((w for w in bpy.context.window_manager.windows if w.as_pointer() == key), None)
            desk = bpy.data.workspaces.get(job['workspace'])
            scene = bpy.data.scenes.get(job['scene'])
            if window is None or desk is None or scene is None or not desk.get('sb_desk'):
                _LAYOUT_JOBS.pop(key, None)
                continue
            job['ticks'] += 1
            if job['ticks'] > 80:
                raise ValueError('Desk layout did not finish. Reopen Storyboard Desk to retry.')
            if window.workspace != desk:
                if job['activated']:
                    _LAYOUT_JOBS.pop(key, None)
                    continue
                window.workspace = desk
                continue
            with bpy.context.temp_override(window=window):
                if not job['activated']:
                    window.scene = scene
                    job['activated'] = True
                elif window.scene != scene:
                    # A timer owns geometry initialization, never subsequent
                    # scene/project navigation by the artist.
                    _LAYOUT_JOBS.pop(key, None)
                    continue
                context = bpy.context
                areas = list(context.screen.areas)
                # Blender can expose transient zero-size placeholders until the
                # previous native operation has been applied.
                if any(area.width < 10 or area.height < 10 for area in areas):
                    continue
                if not job['split']:
                    if len(areas) > 1:
                        _join_once(context)
                        continue
                    area = areas[0]
                    area.type = 'VIEW_3D'
                    with context.temp_override(area=area):
                        result = bpy.ops.screen.area_split(direction='HORIZONTAL', factor=.19)
                    if result != {'FINISHED'}:
                        raise ValueError('Blender could not create the Desk filmstrip')
                    job['split'] = True
                    continue
                if len(areas) != 2:
                    continue
                pair = _horizontal_pair(areas)
                if pair is None:
                    # A saved or externally rearranged side-by-side layout is
                    # not a horizontal split. Rebuild instead of converting
                    # the same min/max-y editor back and forth indefinitely.
                    job['split'] = False
                    continue
                strip, canvas = pair
                strip.type = 'DOPESHEET_EDITOR'
                strip.ui_type = 'TIMELINE'
                canvas.type = 'VIEW_3D'
                _prepare(context, scene)
                if not layout_ready(context):
                    desired = min(190, max(150, round(window.height * .18)))
                    delta = desired-strip.height
                    if delta:
                        with context.temp_override(area=strip):
                            bpy.ops.screen.area_move(x=strip.x+strip.width//2,
                                                     y=strip.y+strip.height, delta=delta)
                    continue
                desk['sb_desk_sized'] = True
                desk['sb_desk_layout_version'] = _LAYOUT_VERSION
                desk.pop('sb_desk_layout_error', None)
                _LAYOUT_JOBS.pop(key, None)
        except (RuntimeError, ValueError, ReferenceError) as exc:
            if desk is not None:
                desk['sb_desk_layout_error'] = str(exc)
                desk['sb_desk_sized'] = False
            _LAYOUT_JOBS.pop(key, None)
    return .1 if _LAYOUT_JOBS else None


def open_desk(context):
    """Select the exact duplicate; initialize geometry only after activation."""
    if not context.window or not context.screen:
        raise ValueError('Open a Blender window before opening Storyboard Desk')
    source_scene = context.scene
    desk = next((workspace for workspace in bpy.data.workspaces if workspace.get('sb_desk')), None)
    if desk is None:
        before = {workspace.as_pointer() for workspace in bpy.data.workspaces}
        if bpy.ops.workspace.duplicate() != {'FINISHED'}:
            raise ValueError('Blender could not create the Storyboard Desk workspace')
        created = [workspace for workspace in bpy.data.workspaces if workspace.as_pointer() not in before]
        if len(created) != 1:
            raise ValueError('Blender did not create a unique Storyboard Desk workspace')
        desk = created[0]
        desk.name = 'Storyboarder Desk'
        desk['sb_desk'] = True
        desk['sb_workspace'] = True
    context.window.workspace = desk
    # Configuration can target the duplicated screen without waiting for the
    # workspace notifier. Never configure context.screen while it is still old.
    screen = context.window.screen if context.window.workspace == desk else desk.screens[0]
    key = context.window.as_pointer()
    with context.temp_override(window=context.window, screen=screen):
        context.window.scene = source_scene
        _prepare(bpy.context, source_scene)
        ready = layout_ready(bpy.context)
        has_two_editors = _existing_split(bpy.context) is not None
    if not ready:
        desk['sb_desk_sized'] = False
        # An explicit open replaces any earlier request, including its source
        # scene. A stale saved version flag does not bypass actual measurement.
        _LAYOUT_JOBS[key] = {'workspace':desk.name, 'scene':source_scene.name,
                             'ticks':0, 'split':has_two_editors,
                             'activated':context.window.workspace == desk}
        if not bpy.app.background and not bpy.app.timers.is_registered(_layout_tick):
            bpy.app.timers.register(_layout_tick, first_interval=.1)
    else:
        desk['sb_desk_sized'] = True
        desk['sb_desk_layout_version'] = _LAYOUT_VERSION
        desk.pop('sb_desk_layout_error', None)
        _LAYOUT_JOBS.pop(key, None)
    return desk


@bpy.app.handlers.persistent
def cancel_layout_jobs(_=None):
    _LAYOUT_JOBS.clear()
    if bpy.app.timers.is_registered(_layout_tick):
        bpy.app.timers.unregister(_layout_tick)


def register():
    if cancel_layout_jobs not in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.append(cancel_layout_jobs)


def unregister():
    cancel_layout_jobs()
    if cancel_layout_jobs in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(cancel_layout_jobs)
