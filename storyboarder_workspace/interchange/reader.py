"""Read-only, bounded Storyboarder scene import."""
from pathlib import Path, PureWindowsPath
from copy import deepcopy
import hashlib
import json
from ..domain.model import Project, Board, Layer, number, MAX_BOARDS

ORDER = ("shot-generator", "reference", "fill", "tone", "pencil", "ink", "notes")
MAX_JSON = 16 * 1024 * 1024

def safe_path(root, name):
    if not isinstance(name, str) or not name or "\x00" in name:
        raise ValueError("Invalid media path")
    value = name.replace("\\", "/")
    if PureWindowsPath(value).drive or value.startswith("/") or ":" in value:
        raise ValueError("Absolute media paths are not allowed")
    root = Path(root).resolve()
    target = (root / value).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Media path escapes the project")
    return target

def media_path(root, name):
    candidate = safe_path(Path(root) / "images", name)
    if candidate.is_file():
        return str(candidate)
    alternative = safe_path(root, name)
    return str(alternative if alternative.is_file() else candidate)

def read_project(filename):
    path = Path(filename).resolve()
    if path.stat().st_size > MAX_JSON:
        raise ValueError("Storyboard JSON exceeds 16 MiB")
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict) or not isinstance(raw.get("boards", []), list):
        raise ValueError("Expected a Storyboarder scene with a board list")
    if len(raw.get("boards", [])) > MAX_BOARDS:
        raise ValueError("Too many boards")
    project = Project(title=path.stem, fps=number(raw.get("fps"), 24, 1, 240),
                      aspect=number(raw.get("aspectRatio"), 16/9, .1, 10),
                      default_ms=number(raw.get("defaultBoardTiming"), 2000),
                      source_path=str(path), source=deepcopy(raw))
    seen = set()
    for i, item in enumerate(raw.get("boards", [])):
        if not isinstance(item, dict):
            raise ValueError("Board must be an object")
        source_uid = str(item.get("uid") or "")
        if source_uid and source_uid in seen:
            project.warnings.append("Duplicate source UID remapped: " + source_uid)
        seen.add(source_uid)
        b = Board(source_uid=source_uid, name=str(item.get("shot") or f"Board {i+1}"),
                  duration_ms=number(item.get("duration"), project.default_ms),
                  notes=str(item.get("notes") or ""), dialogue=str(item.get("dialogue") or ""),
                  source=deepcopy(item))
        layers = item.get("layers", {})
        if not isinstance(layers, dict):
            raise ValueError("Layers must be an object")
        # Prefer the supplied composite, otherwise preserve the known layer stack.
        main = media_path(path.parent, item["url"]) if item.get("url") else ""
        if main and Path(main).is_file():
            b.layers.append(Layer("composite", main))
        else:
            for kind in ORDER:
                if kind in layers:
                    spec = layers[kind]
                    if not isinstance(spec, dict):
                        raise ValueError("Invalid layer")
                    if spec.get("url"):
                        b.layers.append(Layer(kind, media_path(path.parent, spec["url"]),
                                              number(spec.get("opacity"), 1, 0, 1)))
        # Validate every supplied path even when a composite is available.
        for spec in layers.values():
            if isinstance(spec, dict) and spec.get("url"):
                media_path(path.parent, spec["url"])
        audio = item.get("audio") or {}
        if not isinstance(audio, dict):
            raise ValueError("Invalid audio")
        if audio.get("filename"):
            b.audio_path = media_path(path.parent, audio["filename"])
            b.audio_duration_ms = number(audio.get("duration"))
        for layer in b.layers:
            if not Path(layer.path).is_file():
                project.warnings.append(f"{b.name}: missing {Path(layer.path).name}")
        unknown = set(layers) - set(ORDER)
        if unknown:
            project.warnings.append(f"{b.name}: unsupported layers: {', '.join(sorted(unknown))}")
        if item.get("sg"):
            project.warnings.append(f"{b.name}: Shot Generator scene retained as provenance, not converted")
        project.boards.append(b)
    if project.boards:
        project.active_id = project.boards[0].id
    return project.validate()

