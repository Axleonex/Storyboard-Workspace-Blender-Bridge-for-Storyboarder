def draw_status(layout, scene):
    from ..persistence.save import label
    layout.label(text=label(scene),icon='FILE_BLEND')
