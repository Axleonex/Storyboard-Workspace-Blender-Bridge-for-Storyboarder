def loss_report(project):
    losses = []
    for b in project.boards:
        if b.object_name:
            losses.append(b.name + ": native strokes flattened to a reference PNG")
        if len(b.source.get("layers", {})) > 1:
            losses.append(b.name + ": original layer stack flattened")
        if b.source.get("sg"):
            losses.append(b.name + ": editable Shot Generator scene not exported")
        if b.source:
            unknown = set(b.source)-{"uid","url","newShot","lastEdited","layers","number","shot","time","duration","notes","dialogue","audio"}
            if unknown:
                losses.append(b.name + ": unsupported metadata retained in local provenance only: " + ", ".join(sorted(unknown)))
    return losses

