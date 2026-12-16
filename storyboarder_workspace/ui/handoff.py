def draw_target(layout, scene, project):
    from ..host import workspace
    ready=not workspace.HANDOFF and scene.get('sb_indicator')==project.active_id
    layout.label(text='Drawing target: '+(project.active.name+' · '+project.active.id[:6] if ready and project.active else 'Wait for selection'),icon='GREASEPENCIL' if ready else 'ERROR')
