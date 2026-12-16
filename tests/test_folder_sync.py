import json
from pathlib import Path
import tempfile
import unittest

from scripts.create_demo import create_demo, png_bytes
from storyboarder_workspace.interchange.folder_sync import sync_project
from storyboarder_workspace.interchange.reader import read_project


class FolderSyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = create_demo(self.root / 'source')
        self.images = self.path.parent / 'images'
        self.render = self.root / 'changed.png'
        self.render.write_bytes(png_bytes(scene=2))

    def test_updates_order_and_adds_board_without_replacing_unchanged_media(self):
        project = read_project(self.path)
        first, second, third = project.boards
        first.duration_ms = 1800
        second.notes = 'New action'
        project.move(third.id, -1)
        extra = project.add('New card')
        result = sync_project(project, {extra.id: self.render})
        current = read_project(self.path)
        self.assertEqual([b.name for b in current.boards], ['Arrival', 'Departure', 'Encounter', 'New card'])
        self.assertEqual(current.boards[2].notes, 'New action')
        self.assertEqual(result.items[third.id]['url'], third.source['url'])
        self.assertEqual(result.items[first.id]['time'], 0)
        self.assertEqual(result.items[third.id]['time'], 1800)
        self.assertEqual(Path(current.boards[3].layers[0].path).read_bytes(), self.render.read_bytes())

    def test_recycles_only_exclusive_media_after_recovery_copy(self):
        raw = json.loads(self.path.read_bytes())
        raw['boards'][1]['audio'] = raw['boards'][0]['audio']
        self.path.write_text(json.dumps(raw), encoding='utf-8')
        project = read_project(self.path)
        deleted = project.boards.pop(1)
        asset = self.images / deleted.source['url']
        unrelated = self.images / 'unrelated.png'
        unrelated.write_bytes(png_bytes())
        calls = []

        def recycle(paths):
            self.assertEqual([b.name for b in read_project(self.path).boards], ['Arrival', 'Departure'])
            calls.extend(paths)
            for path in paths:
                path.rename(self.root / path.name)

        result = sync_project(project, {}, recycle=recycle)
        self.assertEqual(calls, [asset, result.backup / 'demo-before-board-deletion.storyboarder'])
        self.assertTrue((self.images / 'demo.wav').is_file())
        self.assertTrue(unrelated.is_file())
        self.assertEqual((result.backup / 'images' / asset.name).read_bytes(), (self.root / asset.name).read_bytes())
        self.assertEqual((self.root / calls[1].name).read_bytes(), (result.backup / self.path.name).read_bytes())
        self.assertEqual(read_project(result.backup / self.path.name).boards[1].source_uid, deleted.source_uid)

    def test_recycle_failure_retains_media_and_reports_backup(self):
        project = read_project(self.path)
        removed = project.boards.pop(1)

        def refuse(_):
            raise OSError('Recycle Bin unavailable')

        result = sync_project(project, {}, recycle=refuse)
        self.assertIn('recycling stopped', result.warning)
        self.assertTrue((self.images / removed.source['url']).is_file())
        self.assertTrue((result.backup / self.path.name).is_file())
        self.assertEqual(len(read_project(self.path).boards), 2)

    def test_changed_source_prevents_publication_and_recycling(self):
        project = read_project(self.path)
        project.boards.pop(1)
        raw = json.loads(self.path.read_bytes())
        raw['boards'][0]['notes'] = 'Another editor'
        payload = json.dumps(raw).encode('utf-8')
        self.path.write_bytes(payload)
        with self.assertRaisesRegex(ValueError, 'Reimport'):
            sync_project(project, {}, recycle=lambda paths: self.fail(str(paths)))
        self.assertEqual(self.path.read_bytes(), payload)
        self.assertFalse((self.path.parent / '.storyboard-workspace-backups').exists())
