"""Publish a single board without accepting unrelated edits into the folder snapshot."""
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from uuid import uuid4

from ..media.revisions import verify_png
from .reader import MAX_JSON, artwork_digest, safe_path

TEXT = ('notes', 'dialogue')
ART = ('url', 'layers', 'thumbnail', 'lastEdited')


def _index(raw, uid):
    boards = raw.get('boards') if isinstance(raw, dict) else None
    if not isinstance(boards, list) or not all(isinstance(b, dict) for b in boards):
        raise ValueError('Invalid Storyboarder board list')
    matches = [i for i, item in enumerate(boards) if str(item.get('uid') or '') == uid]
    if len(matches) != 1:
        raise ValueError('Board missing or duplicated in Storyboarder. Save your .blend and reimport')
    index = matches[0]
    if boards[index].get('sg') or boards[index].get('link'):
        raise ValueError('Export a Storyboarder copy for a board with Shot Generator or linked artwork')
    return index


def target(project):
    board = project.active
    if not project.source_path or not board or not board.source_uid:
        raise ValueError('Select a board imported from a Storyboarder project')
    path = Path(project.source_path).resolve()
    if path.suffix.lower() != '.storyboarder' or not path.is_file():
        raise ValueError('The original Storyboarder project is unavailable')
    return path, _index(project.source, board.source_uid)


def _text(item, field):
    return str(item.get(field) or '')


@dataclass
class Review:
    original: bytes
    raw: dict
    index: int
    digest: str
    token: str
    conflicts: list

    @property
    def item(self):
        return self.raw['boards'][self.index]

    def check(self, choices, token):
        if token and self.token != token:
            raise ValueError('Board changed during review. Open Save Board to Storyboarder again')
        for field in self.conflicts:
            if not token or choices.get(field) not in ('BLENDER', 'STORYBOARDER'):
                raise ValueError(f'Choose which {field} to keep in Save Board to Storyboarder')


def review(project):
    path, baseline_index = target(project)
    with path.open('rb') as stream:
        original = stream.read(MAX_JSON + 1)
    if len(original) > MAX_JSON:
        raise ValueError('Storyboarder JSON exceeds 16 MiB')
    raw = json.loads(original.decode('utf-8-sig'))
    board = project.active
    index = _index(raw, board.source_uid)
    base = project.source['boards'][baseline_index]
    item = raw['boards'][index]
    if raw.get('aspectRatio') != project.source.get('aspectRatio'):
        raise ValueError('Storyboarder aspect ratio changed. Save your .blend and reimport')
    digest = artwork_digest(path.parent, item)
    conflicts = []
    if (any(base.get(k) != item.get(k) for k in ('url', 'layers'))
            or (board.source_art_digest and digest != board.source_art_digest)
            or (not board.source_art_digest and item.get('lastEdited') != base.get('lastEdited'))):
        conflicts.append('artwork')
    for key in TEXT:
        local = getattr(board, key)
        remote = _text(item, key)
        if local != remote and local != _text(base, key) and remote != _text(base, key):
            conflicts.append(key)
    # Bind choices to the precise board reviewed, not other cards or their order.
    snapshot = [str(path), board.id, base, board.notes, board.dialogue, item, digest]
    token = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    return Review(original, raw, index, digest, token, conflicts)


def _remember(project, base, item, digest):
    # Keep the folder guard stale for any external changes we have not imported.
    # A future Save to Folder must not undo remote reorders, deletions, etc.
    board = project.active
    for key in TEXT:
        value = _text(item, key)
        if getattr(board, key) != value:
            setattr(board, key, value)
            project.revision += 1
    for key in TEXT + (ART if digest else ()):
        if key in item:
            base[key] = deepcopy(item[key])
        else:
            base.pop(key, None)
    if digest:
        board.source_art_digest = digest
    board.source = deepcopy(base)


def save_board(project, rendered, *, choices=None, token=''):
    """Merge into the latest file and advance only the accepted fields in memory."""
    path, baseline_index = target(project)
    base = project.source['boards'][baseline_index]
    choices = choices or {}
    lock = safe_path(path.parent, f'.{path.name}.blender-writeback.lock')
    try:
        flag = lock.open('xb')
    except FileExistsError:
        raise ValueError('A Blender write to this Storyboarder project is already in progress') from None
    flag.close()
    created = []
    published = False
    try:
        current = review(project)
        current.check(choices, token)
        amended = deepcopy(current.raw)
        item = amended['boards'][current.index]
        for key in TEXT:
            local = getattr(project.active, key)
            if local != _text(base, key) and (
                    key not in current.conflicts or choices[key] == 'BLENDER'):
                item[key] = local
        write_art = 'artwork' not in current.conflicts or choices['artwork'] == 'BLENDER'
        nonce = uuid4().hex
        media_names = []
        if write_art:
            verify_png(rendered)
            uid = project.active.source_uid
            filename_uid = uid if len(uid) == 5 and uid.isascii() and uid.isalnum() else nonce[:5]
            stem = f'board-{current.index+1}-{filename_uid}-blend-{nonce[:12]}'
            # A composite on disk at board.url would trigger Storyboarder migration.
            layer, thumb = stem + '-fill.png', stem + '-thumbnail.png'
            item.update(url=stem + '.png', layers={'fill': {'url': layer}})
            if 'thumbnail' in item:
                item['thumbnail'] = thumb
            media_names = [layer, thumb]
        if item == current.item:
            _remember(project, base, item, None)
            return amended, item, None

        payload = json.dumps(amended, ensure_ascii=False, indent=2).encode('utf-8')
        if len(payload) > MAX_JSON:
            raise ValueError('Updated Storyboarder JSON exceeds 16 MiB')
        image_folder = safe_path(path.parent, 'images')
        if write_art:
            image_folder.mkdir(exist_ok=True)
        backups = safe_path(path.parent, '.storyboard-workspace-backups')
        backups.mkdir(exist_ok=True)
        backup = backups / f'{path.stem}-{nonce}.storyboarder'
        with tempfile.TemporaryDirectory(prefix='.sb-write-', dir=path.parent) as staging:
            updated = Path(staging) / path.name
            updated.write_bytes(payload)
            for name in media_names:
                media = safe_path(image_folder, name)
                with media.open('xb') as destination, Path(rendered).open('rb') as source:
                    created.append(media)
                    shutil.copyfileobj(source, destination)
                verify_png(media)
            digest = artwork_digest(path.parent, item) if write_art else None
            with backup.open('xb') as handle:
                created.append(backup)
                handle.write(current.original)
            if artwork_digest(path.parent, current.item) != current.digest:
                raise ValueError('Artwork changed while saving. Review the board again')
            with path.open('rb') as handle:
                if handle.read(MAX_JSON+1) != current.original:
                    raise ValueError('Storyboarder changed while saving. Review the board again')
            os.replace(updated, path)
            published = True
        _remember(project, base, item, digest)
        return amended, item, backup
    finally:
        if not published:
            for created_path in reversed(created):
                created_path.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
