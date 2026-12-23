"""Pure document model. No native scene, frame or strip owns narrative identity."""
from dataclasses import dataclass, field, asdict
from copy import deepcopy
import json
import math
import uuid

SCHEMA = 1
MAX_BOARDS = 10000

def uid():
    return uuid.uuid4().hex

def number(value, default=0.0, minimum=0.0, maximum=86400000.0):
    if value is None:
        value = default
    if isinstance(value, bool):
        raise ValueError("Boolean is not a duration or rate")
    try:
        value = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid numeric value") from exc
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Numeric value outside supported bounds")
    return value

@dataclass
class Layer:
    kind: str
    path: str = ""
    opacity: float = 1.0
    image: str = ""

@dataclass
class Board:
    id: str = field(default_factory=uid)
    source_uid: str = ""
    name: str = "Board"
    duration_ms: float = 2000.0
    notes: str = ""
    dialogue: str = ""
    layers: list = field(default_factory=list)
    object_name: str = ""
    audio_path: str = ""
    audio_sound: str = ""
    audio_duration_ms: float = 0.0
    source: dict = field(default_factory=dict)
    source_art_digest: str = ""
    def clone(self):
        result = deepcopy(self)
        result.id = uid()
        result.source_uid = ""
        result.name += " copy"
        result.object_name = ""
        # Host adapter must also clone native working art before publishing.
        return result

@dataclass
class Project:
    schema: int = SCHEMA
    id: str = field(default_factory=uid)
    title: str = "Untitled storyboard"
    fps: float = 24.0
    aspect: float = 16.0 / 9.0
    default_ms: float = 2000.0
    boards: list = field(default_factory=list)
    active_id: str = ""
    revision: int = 0
    saved_revision: int = -1
    source_path: str = ""
    source: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    @property
    def active(self):
        return next((b for b in self.boards if b.id == self.active_id), None)
    def validate(self):
        if self.schema != SCHEMA:
            raise ValueError("Unsupported document schema; preserve the file and upgrade explicitly")
        if len(self.boards) > MAX_BOARDS:
            raise ValueError("Too many boards")
        ids = [b.id for b in self.boards]
        if len(set(ids)) != len(ids) or any(not x for x in ids):
            raise ValueError("Ambiguous or empty board identity")
        if self.boards and self.active_id not in ids:
            raise ValueError("Active board does not exist")
        self.fps = number(self.fps, 24, 1, 240)
        self.aspect = number(self.aspect, 16/9, .1, 10)
        self.default_ms = number(self.default_ms, 2000)
        for b in self.boards:
            b.name = 'Board' if b.name is None else str(b.name)
            b.notes = '' if b.notes is None else str(b.notes)
            b.dialogue = '' if b.dialogue is None else str(b.dialogue)
            b.duration_ms = number(b.duration_ms, self.default_ms)
            b.audio_duration_ms = number(b.audio_duration_ms)
            if len(b.layers) > 32:
                raise ValueError("Too many layers")
            for layer in b.layers:
                layer.opacity = number(layer.opacity, 1, 0, 1)
        return self
    def add(self, name="Board"):
        b = Board(name=name, duration_ms=self.default_ms)
        self.boards.append(b)
        self.active_id = b.id
        self.revision += 1
        return b
    def duplicate(self, board_id):
        b = next(b for b in self.boards if b.id == board_id)
        clone = b.clone()
        self.boards.insert(self.boards.index(b)+1, clone)
        self.active_id = clone.id
        self.revision += 1
        return clone
    def move(self, board_id, delta):
        pos = next(i for i,b in enumerate(self.boards) if b.id == board_id)
        target = max(0, min(len(self.boards)-1, pos+delta))
        self.boards.insert(target, self.boards.pop(pos))
        self.revision += 1
    def dumps(self):
        self.validate()
        return json.dumps(asdict(self), ensure_ascii=False, allow_nan=False)
    @classmethod
    def loads(cls, text):
        data = json.loads(text)
        if data.get("schema") != SCHEMA:
            raise ValueError("Unsupported document schema")
        data["boards"] = [Board(**{**b, "layers": [Layer(**l) for l in b.get("layers", [])]}) for b in data.get("boards", [])]
        return cls(**data).validate()

