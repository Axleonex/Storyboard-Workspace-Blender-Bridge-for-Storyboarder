"""Original native Blender storyboard workspace."""
bl_info = {"name": "Storyboard Workspace", "author": "Storyboarder Porter contributors", "version": (0, 5, 17), "blender": (4, 0, 0), "location": "Storyboarder Desk workspace / 3D View > Sidebar > Desk", "category": "Animation"}
def register():
    from .host.board_operators import register as do_register
    do_register()
    from .desk import register as register_desk
    try:
        register_desk()
    except Exception:
        from .host.board_operators import unregister as undo_register
        undo_register()
        raise
def unregister():
    from .desk import unregister as unregister_desk
    unregister_desk()
    from .host.board_operators import unregister as do_unregister
    do_unregister()

