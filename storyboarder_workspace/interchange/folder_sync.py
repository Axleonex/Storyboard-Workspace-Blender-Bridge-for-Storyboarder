"""Publish an imported storyboard back to its original project folder."""
from copy import deepcopy
from dataclasses import dataclass
import filecmp
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import tempfile
from uuid import uuid4

from ..media.revisions import verify_png
from .reader import MAX_JSON
from .recycle import is_link, recycle_files


@dataclass
class SyncResult:
    source: dict
    items: dict
    backup: Path | None = None
    recycled: int = 0
    warning: str = ''


def source_file(project):
    path = Path(project.source_path)
    if not project.source_path or not path.is_absolute() or path.suffix.lower() != '.storyboarder':
        raise ValueError('Import an existing Storyboarder project to save to its folder')
    if not path.is_file() or any(is_link(parent) for parent in (path, *path.parents)):
        raise ValueError('The original project must be available through a regular folder path')
    return path.resolve(strict=True)


def _read(path):
    with path.open('rb') as stream:
        source = stream.read(MAX_JSON + 1)
    if len(source) > MAX_JSON:
        raise ValueError('Storyboard JSON exceeds 16 MiB')
    return source


def read_source(project, path):
    original = _read(path)
    raw = json.loads(original.decode('utf-8-sig'))
    if not isinstance(raw, dict) or raw != project.source:
        raise ValueError('Storyboarder changed this folder. Reimport before syncing again')
    items = raw.get('boards')
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError('The original project has no valid board list')
    indexed = {str(item.get('uid') or ''): item for item in items}
    if '' in indexed or len(indexed) != len(items):
        raise ValueError('Board IDs in the original Storyboarder project must be present and unique')
    return original, raw, indexed


def _flat_filename(value):
    if not isinstance(value, str) or not value or '\x00' in value:
        return None
    path = PureWindowsPath(value)
    if path.drive or len(path.parts) != 1 or path.name in {'.', '..'} or ':' in value:
        return None
    return path.name


def _board_media(item):
    yield item.get('url')
    yield item.get('thumbnail')
    audio = item.get('audio')
    if isinstance(audio, dict):
        yield audio.get('filename')
    layers = item.get('layers', {})
    if isinstance(layers, dict):
        for layer in layers.values():
            if isinstance(layer, dict):
                yield layer.get('url')
    url = _flat_filename(item.get('url'))
    if url:
        yield Path(url).stem + '-thumbnail.png'


def _used_names(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from _used_names(child)
    elif isinstance(value, list):
        for child in value:
            yield from _used_names(child)
    elif isinstance(value, str):
        yield PureWindowsPath(value).name.casefold()


def _retired_media(path, images, removed, amended, retained):
    if not removed or not images.is_dir():
        return ()
    if any(sibling != path for sibling in path.parent.glob('*.storyboarder')):
        raise ValueError('Keep one Storyboarder project per folder before syncing board deletions')
    used = set(_used_names(amended))
    for item in retained:
        # Keep all pre-sync assets for boards that remain in the project.
        used.update(name.casefold() for value in _board_media(item) if (name := _flat_filename(value)))
    candidates = {}
    for item in removed:
        for value in _board_media(item):
            name = _flat_filename(value)
            if name and name.casefold() not in used:
                asset = images / name
                if asset.is_file() and not is_link(asset):
                    candidates[name.casefold()] = asset
    return tuple(candidates.values())


def _make_update(project, raw, indexed, rendered, audio_files):
    amended = deepcopy(raw)
    amended['boards'] = []
    assigned, retained, staged = {}, set(), {}
    used = set(indexed)
    elapsed = 0.0
    for i, board in enumerate(project.boards):
        uid = board.source_uid
        if uid:
            if uid not in indexed or uid in retained:
                raise ValueError('A Blender board no longer matches a unique Storyboarder board')
            retained.add(uid)
            item = deepcopy(indexed[uid])
        else:
            uid = uuid4().hex[:5].upper()
            while uid in used:
                uid = uuid4().hex[:5].upper()
            used.add(uid)
            item = {'uid': uid, 'newShot': bool(board.source.get('newShot', False))}
        item.update(shot=board.name, notes=board.notes, dialogue=board.dialogue,
                    duration=board.duration_ms, time=elapsed)
        elapsed += board.duration_ms
        if board.id in rendered:
            if item.get('sg') or item.get('link'):
                raise ValueError(f'{board.name}: export a copy to flatten Shot Generator or linked artwork')
            verify_png(rendered[board.id])
            file_uid = uid if len(uid) == 5 and uid.isascii() and uid.isalnum() else uuid4().hex[:5]
            stem = f'board-{i+1}-{file_uid}-blend-{uuid4().hex[:12]}'
            layer = stem + '-fill.png'
            thumbnail = stem + '-thumbnail.png'
            item.update(url=stem + '.png', layers={'fill': {'url': layer}}, thumbnail=thumbnail)
            staged[layer] = staged[thumbnail] = Path(rendered[board.id])
        elif not board.source_uid:
            raise ValueError('Render all new boards before syncing')
        if not board.source_uid and (board.audio_path or board.audio_sound):
            audio = Path(audio_files.get(board.id, ''))
            if not audio.is_file() or audio.suffix.lower() not in {'.wav', '.mp3', '.ogg', '.flac'}:
                raise ValueError(f'{board.name}: audio is missing or unsupported')
            name = f'board-{i+1}-{uid}-{uuid4().hex[:12]}{audio.suffix.lower()}'
            staged[name] = audio
            item['audio'] = {'filename': name, 'duration': board.audio_duration_ms}
        assigned[board.id] = item
        amended['boards'].append(item)
    removed = [item for uid, item in indexed.items() if uid not in retained]
    return amended, assigned, staged, removed, [indexed[uid] for uid in retained]


def _signature(path):
    if is_link(path):
        raise ValueError('A board media path changed to a link during sync')
    info = path.stat()
    return info.st_ino, info.st_size, info.st_mtime_ns


def _write_new(path, data):
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def sync_project(project, rendered, audio_files=None, *, recycle=recycle_files):
    """Publish the file and recoverable backups before recycling old media."""
    project.validate()
    path = source_file(project)
    if not project.boards:
        raise ValueError('Keep at least one board before saving to the folder')
    lock = path.parent / f'.{path.name}.blender-writeback.lock'
    try:
        lock.open('xb').close()
    except FileExistsError:
        raise ValueError('A Blender write to this Storyboarder folder is already in progress') from None

    created, published = [], False
    try:
        original, raw, indexed = read_source(project, path)
        amended, items, staged, removed, retained = _make_update(project, raw, indexed, rendered, audio_files or {})
        if amended == raw:
            return SyncResult(amended, items)
        payload = json.dumps(amended, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8')
        if len(payload) > MAX_JSON:
            raise ValueError('Updated Storyboarder JSON exceeds 16 MiB')
        images = path.parent / 'images'
        backups = path.parent / '.storyboard-workspace-backups'
        for folder in (images, backups):
            if (folder.exists() or folder.is_symlink()) and (is_link(folder) or not folder.is_dir()):
                raise ValueError(f'{folder.name} must be a regular folder')
        retired = _retired_media(path, images, removed, amended, retained)
        signatures = {asset: _signature(asset) for asset in retired}
        backup = backups / f'folder-{uuid4().hex}'
        backup.mkdir(parents=True)
        _write_new(backup / path.name, original)
        recycle_manifest = None
        if removed:
            recycle_manifest = backup / f'{path.stem}-before-board-deletion.storyboarder'
            _write_new(recycle_manifest, original)
        if retired:
            backup_images = backup / 'images'
            backup_images.mkdir()
            for asset in retired:
                media_backup = backup_images / asset.name
                shutil.copy2(asset, media_backup)
                with media_backup.open('r+b') as saved:
                    os.fsync(saved.fileno())
                if not filecmp.cmp(asset, media_backup, shallow=False):
                    raise OSError(f'Could not verify the recovery copy of {asset.name}')
        if staged:
            images.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.sb-folder-', dir=path.parent) as temp:
            next_manifest = Path(temp) / path.name
            _write_new(next_manifest, payload)
            for name, source in staged.items():
                dest = images / name
                with dest.open('xb') as output:
                    created.append(dest)
                    with source.open('rb') as input_file:
                        shutil.copyfileobj(input_file, output)
                    output.flush()
                    os.fsync(output.fileno())
                if dest.suffix.lower() == '.png':
                    verify_png(dest)
            if source_file(project) != path or _read(path) != original:
                raise ValueError('Storyboarder changed during sync. Reimport before retrying')
            os.replace(next_manifest, path)
            published = True
        result = SyncResult(amended, items, backup)
        if recycle_manifest:
            try:
                if _read(path) != payload or any(_signature(asset) != signatures[asset] for asset in retired):
                    raise ValueError('The source folder changed before recycling')
                recycle((*retired, recycle_manifest))
                result.recycled = len(retired)
            except (ValueError, OSError) as exc:
                result.warning = f'Storyboard saved, but recycling stopped: {exc}. Backup: {backup.name}'
        return result
    finally:
        if not published:
            for dest in created:
                dest.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
