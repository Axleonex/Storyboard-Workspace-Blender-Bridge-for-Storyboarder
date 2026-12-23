from pathlib import Path
import json
import os
import re
import shutil
import tempfile
from ..media.revisions import verify_png
from .compatibility import loss_report


AUDIO_EXTENSIONS = {'.wav', '.mp3', '.ogg', '.flac', '.mp4'}


def copy_destination(project, directory):
    """The picker accepts an existing parent or an explicit new folder."""
    if not directory:
        raise ValueError('Choose a folder for the Storyboarder copy')
    parent = Path(directory).expanduser().resolve()
    if not parent.exists():
        return parent
    if not parent.is_dir():
        raise ValueError('Choose a folder, not a file')
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', project.title or '')[:72].strip(' .')
    stem = (name or 'Storyboard') + '-Export'
    dest = parent / stem
    number = 2
    while os.path.lexists(dest):
        dest = parent / f'{stem}-{number}'
        number += 1
    return dest


def validate_export(project, destination, acknowledge, audio_files):
    """Check the same inputs before rendering and before committing a copy."""
    project.validate()
    if not project.boards:
        raise ValueError('Add a board before exporting')
    losses = loss_report(project)
    if losses and not acknowledge:
        raise ValueError('Check "Flatten artwork and omit unsupported source data" in Export Options')
    dest = Path(destination)
    if os.path.lexists(dest):
        raise ValueError('Export folder already exists. Choose its parent and export again')
    if project.source_path and dest.resolve() == Path(project.source_path).resolve().parent:
        raise ValueError('Cannot replace source project')
    for board in project.boards:
        if not (board.audio_path or board.audio_sound):
            continue
        sound = (audio_files or {}).get(board.id)
        if not sound or not Path(sound).is_file() or not Path(sound).stat().st_size:
            raise ValueError(f'{board.name}: missing or empty audio. Relink it before exporting')
        suffix = Path(sound).suffix.lower()
        if suffix not in AUDIO_EXTENSIONS:
            formats = ', '.join(sorted(AUDIO_EXTENSIONS))
            raise ValueError(f'{board.name}: unsupported audio format ({suffix or "no extension"}). Use {formats}')
        with Path(sound).open('rb') as stream:
            stream.read(1)
    return losses


def export_project(project, destination, rendered, acknowledge=False, audio_files=None):
    dest = Path(destination).absolute()
    losses = validate_export(project, dest, acknowledge, audio_files)
    filename = dest.name + '.storyboarder'
    # Validate every render before creating output.
    for b in project.boards:
        verify_png(rendered[b.id])
    dest.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".sb-export-", dir=str(dest.parent)))
    try:
        images = stage/"images"; images.mkdir()
        sequence = stage/'sequence'; sequence.mkdir()
        out = {"version": "2.1.0", "aspectRatio": project.aspect, "fps": project.fps,
               "defaultBoardTiming": project.default_ms, "boards": []}
        manifest = {"schema":1, "title":project.title, "losses":losses, "boards":[]}
        elapsed = 0.0
        used = set()
        for i,b in enumerate(project.boards):
            export_uid = b.source_uid if len(b.source_uid)==5 and b.source_uid.isalnum() and b.source_uid not in used else b.id[:5].upper()
            while export_uid in used:
                import uuid
                export_uid = uuid.uuid4().hex[:5].upper()
            used.add(export_uid)
            name = f"board-{i+1}-{export_uid}.png"
            shutil.copyfile(rendered[b.id], images/name)
            sequence_name = f'{i+1:05d}.png'
            shutil.copyfile(rendered[b.id],sequence/sequence_name)
            # Storyboarder normalizes layer names from board.url on load. A shared
            # composite/reference filename is moved away, producing missing media.
            reference_name = name.replace('.png','-reference.png')
            thumbnail_name = name.replace('.png','-thumbnail.png')
            shutil.copyfile(rendered[b.id],images/reference_name)
            shutil.copyfile(rendered[b.id],images/thumbnail_name)
            item={"uid":export_uid,"url":name,"shot":b.name,"newShot":bool(b.source.get("newShot",False)),
                  "duration":b.duration_ms,"time":elapsed,"notes":b.notes,"dialogue":b.dialogue,
                  "layers":{"reference":{"url":reference_name,"opacity":1}}}
            if b.audio_path or b.audio_sound:
                sound = Path(audio_files[b.id])
                suffix = sound.suffix.lower()
                audio_name=f"board-{i+1}-{export_uid}{suffix}"
                shutil.copyfile(sound,images/audio_name)
                item["audio"]={"filename":audio_name,"duration":b.audio_duration_ms}
            out["boards"].append(item)
            manifest["boards"].append({"id":b.id,"name":b.name,"image":"sequence/"+sequence_name,"storyboarder_image":"images/"+name,"duration_ms":b.duration_ms})
            elapsed += b.duration_ms
        (stage/filename).write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding="utf-8")
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
        # New directory publication only; do not merge with a preexisting destination.
        if os.path.lexists(dest):
            raise ValueError("Destination appeared during export")
        os.rename(stage,dest)
        return str(dest/filename)
    finally:
        if stage.exists():
            shutil.rmtree(stage)

