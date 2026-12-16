"""Native storyboard desk surfaces, registered after the document adapters."""

_registered = []


def register():
    from . import workspace, operators, transfer, filmstrip, playhead, folder_save, ui
    if _registered:
        return
    try:
        for module in (workspace, operators, transfer, filmstrip, playhead, folder_save, ui):
            module.register()
            _registered.append(module)
    except Exception:
        unregister()
        raise


def unregister():
    while _registered:
        _registered.pop().unregister()
