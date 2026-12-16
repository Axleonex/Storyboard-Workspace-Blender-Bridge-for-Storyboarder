"""Build deterministic Blender extension and legacy add-on install ZIPs."""
from pathlib import Path
import hashlib
import json
import tomllib
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def _write_archive(target, entries):
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path, name in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 10, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())


def build():
    source = ROOT / 'storyboarder_workspace'
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    metadata = tomllib.loads((source / 'blender_manifest.toml').read_text(encoding='utf-8'))
    stem = f"{source.name}-{metadata['version']}"
    target = output / f'{stem}.zip'
    legacy = output / f'{stem}-legacy.zip'
    files = sorted(path for path in source.rglob('*') if path.is_file()
                   and '__pycache__' not in path.parts and path.suffix in {'.py', '.toml'})
    entries = [(path, path.relative_to(source).as_posix()) for path in files]
    entries += [(ROOT / name, name) for name in ('LICENSE', 'README.md')]
    _write_archive(target, entries)
    # Blender 4.0/4.1 needs the module directory and bl_info for Install Add-on.
    _write_archive(legacy, [(path, f'{source.name}/{name}') for path, name in entries
                            if name != 'blender_manifest.toml'])
    manifest = {
        'archive': target.name,
        'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
        'legacy_archive': legacy.name,
        'legacy_sha256': hashlib.sha256(legacy.read_bytes()).hexdigest(),
        'source_files': len(files),
        'status': 'local-preview',
    }
    (output / 'release.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest))
    return target


if __name__ == '__main__':
    build()
