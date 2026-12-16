"""One timing map for camera backgrounds and Timeline thumbnails."""
from copy import copy
from ..playback.timing import boundaries


def ranges(project, fps):
    projection = copy(project)
    projection.fps = fps
    return boundaries(projection, include_audio=False)


def board_at_frame(marks, frame):
    return next((board for board, start, end in marks if start <= frame < end), '')


def at_frame(rows, frame, start=1):
    local = frame - start + 1
    return next((row for row in rows if row['start'] <= local < row['end']), None)


def fit_image(x, y, width, height, aspect):
    """Contain the image without distortion inside a clipped board interval."""
    w = min(width, height * aspect)
    h = w / aspect
    return x + (width-w)/2, y + (height-h)/2, w, h
