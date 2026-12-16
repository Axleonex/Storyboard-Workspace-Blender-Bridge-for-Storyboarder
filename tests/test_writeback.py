import json
from pathlib import Path
import tempfile
import unittest

from scripts.create_demo import create_demo, png_bytes
from storyboarder_workspace.interchange.reader import read_project
from storyboarder_workspace.interchange.writeback import save_board


class BoardWritebackTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = create_demo(self.root / 'project')
        self.before = self.path.read_bytes()
        self.media = {p: p.read_bytes() for p in (self.path.parent / 'images').iterdir()}
        self.project = read_project(self.path)
        self.rendered = self.root / 'blender.png'
        self.rendered.write_bytes(png_bytes(scene=2))

    def test_only_active_artwork_changes_and_project_can_reimport(self):
        source, board, backup = save_board(self.project, self.rendered)
        self.assertEqual(backup.read_bytes(), self.before)
        original = json.loads(self.before)
        self.assertEqual(source['boards'][1:], original['boards'][1:])
        for key, value in original['boards'][0].items():
            if key not in {'url', 'layers'}:
                self.assertEqual(board[key], value)
        reopened = read_project(self.path)
        self.assertEqual(reopened.source, source)
        media = Path(reopened.active.layers[0].path)
        base = media.parent / board['url']
        self.assertFalse(base.exists(), 'A composite at board.url triggers Storyboarder migration')
        self.assertEqual(media.name, base.stem + '-fill.png')
        thumb = base.with_name(base.stem + '-thumbnail.png')
        for path in (media, thumb):
            self.assertEqual(path.read_bytes(), self.rendered.read_bytes())
        for path, data in self.media.items():
            self.assertEqual(path.read_bytes(), data)

    def test_stale_document_cannot_overwrite_storyboarder_changes(self):
        changed = json.loads(self.before)
        changed['boards'][1]['notes'] = 'Edited in Storyboarder'
        newer = json.dumps(changed).encode('utf-8')
        self.path.write_bytes(newer)
        with self.assertRaisesRegex(ValueError, 'Reimport'):
            save_board(self.project, self.rendered)
        self.assertEqual(self.path.read_bytes(), newer)
        self.assertEqual(set(self.media), set((self.path.parent / 'images').iterdir()))

    def test_boards_without_a_unique_source_cannot_write_back(self):
        self.project.active.source_uid = ''
        with self.assertRaisesRegex(ValueError, 'imported'):
            save_board(self.project, self.rendered)
        self.assertEqual(self.path.read_bytes(), self.before)
