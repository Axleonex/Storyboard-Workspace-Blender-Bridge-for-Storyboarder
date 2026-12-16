"""Publish one rendered board to a closed Storyboarder project."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import tempfile
from uuid import uuid4

from ..media.revisions import verify_png
from .reader import MAX_JSON, safe_path


def target(project):
    board = project.active
    if not project.source_path or not board or not board.source_uid:
        raise ValueError('Select a board imported from a Storyboarder project')
    path = Path(project.source_path).resolve()
    if path.suffix.lower() != '.storyboarder' or not path.is_file():
        raise ValueError('The original Storyboarder project is unavailable')
    matches = [index for index, item in enumerate(project.source.get('boards', []))
               if str(item.get('uid') or '') == board.source_uid]
    if len(matches) != 1:
        raise ValueError('The selected board needs a unique original Storyboarder ID')
    index = matches[0]
    original = project.source['boards'][index]
    if original.get('sg') or original.get('link'):
        raise ValueError('Export a Storyboarder copy for a board with Shot Generator or linked artwork')
    return path, index


def save_board(project, rendered):
    path, index = target(project)
    verify_png(rendered)
    token = uuid4().hex
    uid = project.active.source_uid
    filename_uid = uid if len(uid) == 5 and uid.isascii() and uid.isalnum() else token[:5]
    stem = f'board-{index+1}-{filename_uid}-blend-{token[:12]}'
    url = stem + '.png'
    # Storyboarder treats an on-disk board.url as old artwork to migrate.
    layer_name = stem + '-fill.png'
    thumbnail = stem + '-thumbnail.png'

    lock = safe_path(path.parent, f'.{path.name}.blender-writeback.lock')
    try:
        flag = lock.open('xb')
    except FileExistsError:
        raise ValueError('A Blender write to this Storyboarder project is already in progress') from None
    flag.close()
    created = []
    published = False
    try:
        with path.open('rb') as handle:
            original = handle.read(MAX_JSON+1)
        if len(original) > MAX_JSON or json.loads(original.decode('utf-8-sig')) != project.source:
            raise ValueError('Storyboarder changed this project. Reimport it before saving artwork back')
        amended = deepcopy(project.source)
        item = amended['boards'][index]
        item['url'] = url
        item['layers'] = {'fill': {'url': layer_name}}
        if 'thumbnail' in item:
            item['thumbnail'] = thumbnail
        payload = json.dumps(amended, ensure_ascii=False, indent=2).encode('utf-8')
        if len(payload) > MAX_JSON:
            raise ValueError('Updated Storyboarder JSON exceeds 16 MiB')

        image_folder = safe_path(path.parent, 'images')
        image_folder.mkdir(exist_ok=True)
        backups = safe_path(path.parent, '.storyboard-workspace-backups')
        backups.mkdir(exist_ok=True)
        backup = backups / f'{path.stem}-{token}.storyboarder'
        with tempfile.TemporaryDirectory(prefix='.sb-write-', dir=path.parent) as staging:
            updated = Path(staging) / path.name
            updated.write_bytes(payload)
            for name in (layer_name, thumbnail):
                media = safe_path(image_folder, name)
                with media.open('xb') as destination, Path(rendered).open('rb') as source:
                    created.append(media)
                    shutil.copyfileobj(source, destination)
                verify_png(media)
            with backup.open('xb') as handle:
                created.append(backup)
                handle.write(original)
            with path.open('rb') as handle:
                if handle.read(MAX_JSON+1) != original:
                    raise ValueError('Storyboarder changed during the save. Reimport it before trying again')
            os.replace(updated, path)
            published = True
        return amended, item, backup
    finally:
        if not published:
            for created_path in reversed(created):
                created_path.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
