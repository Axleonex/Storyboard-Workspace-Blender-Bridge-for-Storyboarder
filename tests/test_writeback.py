import json
from pathlib import Path
import tempfile
import unittest

from scripts.create_demo import create_demo, png_bytes
from storyboarder_workspace.interchange.reader import read_project
from storyboarder_workspace.interchange.folder_sync import read_source
from storyboarder_workspace.interchange.writeback import review, save_board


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

    def test_unrelated_edits_and_reorder_survive_multiple_saves(self):
        changed = json.loads(self.before)
        changed['boards'][1]['notes'] = 'Edited in Storyboarder'
        changed['boards'][1]['layers'] = {'reference': {'url': 'other.png'}}
        changed['boards'].reverse()
        changed['external'] = 42
        newer = json.dumps(changed).encode()
        self.path.write_bytes(newer)
        self.project.active.notes = 'New notes'
        self.project.active.dialogue = 'New line'
        source, board, backup = save_board(self.project, self.rendered)
        self.assertEqual(backup.read_bytes(), newer)
        self.assertEqual(source['boards'][:-1], changed['boards'][:-1])
        self.assertEqual(source['external'], 42)
        self.assertEqual(source['boards'][-1], board)
        self.assertEqual((board['notes'], board['dialogue']), ('New notes', 'New line'))
        self.assertEqual(review(self.project).conflicts, [])
        self.project.active.notes = ''
        source, board, _ = save_board(self.project, self.rendered)
        self.assertEqual(board['notes'], '')
        self.assertEqual(source['boards'][:-1], changed['boards'][:-1])
        # Saving one board must not implicitly accept these changes for folder sync.
        with self.assertRaisesRegex(ValueError, 'Reimport'):
            read_source(self.project, self.path)

    def test_remote_only_text_merges_with_local_dialogue_without_touching_metadata(self):
        changed = json.loads(self.before)
        changed['boards'][0].update(notes='From app', duration=99, action='Pause')
        self.path.write_text(json.dumps(changed))
        self.project.active.dialogue = 'From Desk'
        self.assertFalse(review(self.project).conflicts)
        _, board, _ = save_board(self.project, self.rendered)
        self.assertEqual((board['notes'], board['dialogue']), ('From app', 'From Desk'))
        self.assertEqual((board['duration'], board['action']), (99, 'Pause'))
        self.assertEqual(self.project.active.notes, 'From app')

    def test_mixed_conflict_choices_and_stale_review(self):
        changed = json.loads(self.before)
        changed['boards'][0].update(notes='App', dialogue='App')
        self.path.write_text(json.dumps(changed))
        self.project.active.notes = self.project.active.dialogue = 'Desk'
        preview = review(self.project)
        self.assertEqual(preview.conflicts, ['notes', 'dialogue'])
        choices = {'notes': 'BLENDER', 'dialogue': 'STORYBOARDER'}
        with self.assertRaisesRegex(ValueError, 'Choose'):
            save_board(self.project, self.rendered, token=preview.token, choices={'notes': 'BLENDER'})
        changed['boards'][0]['notes'] = 'Second edit'
        self.path.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, 'changed during review'):
            save_board(self.project, self.rendered, token=preview.token, choices=choices)
        self.assertEqual(set(self.media), set((self.path.parent / 'images').iterdir()))
        self.assertEqual(json.loads(self.path.read_bytes()), changed)
        _, board, _ = save_board(self.project, self.rendered, token=review(self.project).token, choices=choices)
        self.assertEqual((board['notes'], board['dialogue']), ('Desk', 'App'))
        self.assertEqual(self.project.active.dialogue, 'App')
        self.assertFalse(review(self.project).conflicts)

    def test_same_filename_artwork_conflict_keep_and_replace(self):
        image = Path(self.project.active.layers[0].path)
        image.write_bytes(png_bytes(scene=1))
        self.assertEqual(review(self.project).conflicts, ['artwork'])
        with self.assertRaisesRegex(ValueError, 'Choose'):
            save_board(self.project, self.rendered)
        self.project.active.notes = 'Note without overwriting art'
        _, board, _ = save_board(self.project, None, choices={'artwork': 'STORYBOARDER'},
                                 token=review(self.project).token)
        self.assertEqual(board['url'], image.name)
        self.assertEqual(board['notes'], self.project.active.notes)
        self.assertEqual(set(self.media), set((self.path.parent / 'images').iterdir()))
        self.assertEqual(review(self.project).conflicts, ['artwork'])
        _, board, _ = save_board(self.project, self.rendered, choices={'artwork': 'BLENDER'},
                                 token=review(self.project).token)
        self.assertNotEqual(board['url'], image.name)
        self.assertFalse(review(self.project).conflicts)
        self.assertEqual(image.read_bytes(), png_bytes(scene=1))

    def test_missing_duplicate_and_linked_targets_block(self):
        for kind in ('missing', 'duplicate', 'link', 'sg'):
            changed = json.loads(self.before)
            boards = changed['boards']
            if kind == 'missing':
                boards.pop(0)
            elif kind == 'duplicate':
                boards.append(boards[0])
            else:
                boards[0][kind] = 'protected'
            self.path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):
                save_board(self.project, self.rendered)
            self.assertEqual(json.loads(self.path.read_bytes()), changed)

    def test_boards_without_a_unique_source_cannot_write_back(self):
        self.project.active.source_uid = ''
        with self.assertRaisesRegex(ValueError, 'imported'):
            save_board(self.project, self.rendered)
        self.assertEqual(self.path.read_bytes(), self.before)
