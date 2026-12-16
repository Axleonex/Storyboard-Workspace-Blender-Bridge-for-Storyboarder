from pathlib import Path
def missing_files(project):
    return [(b.id, l.kind, l.path) for b in project.boards for l in b.layers
            if not l.image and (not l.path or not Path(l.path).is_file())]
def relink_layer(board, index, filename):
    path = Path(filename).resolve()
    if not path.is_file():
        raise ValueError("Relink target is not a file")
    board.layers[index].path = str(path)
    board.layers[index].image = ""

