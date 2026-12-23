import unittest
import tempfile
import json
from pathlib import Path
from scripts.create_demo import create_demo
from storyboarder_workspace.interchange.reader import read_project
from storyboarder_workspace.interchange.writer import export_project
class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name).resolve();self.path=create_demo(self.root/"source")
        self.p=read_project(self.path);self.renders={b.id:b.layers[0].path for b in self.p.boards}
        self.audio={self.p.boards[0].id:self.p.boards[0].audio_path}
    def tearDown(self):self.temp.cleanup()
    def test_supported_roundtrip(self):
        out=export_project(self.p,self.root/"output",self.renders,audio_files=self.audio)
        q=read_project(out)
        self.assertEqual([b.name for b in q.boards],[b.name for b in self.p.boards])
        self.assertEqual([b.duration_ms for b in q.boards],[b.duration_ms for b in self.p.boards])
        self.assertEqual(Path(q.boards[0].layers[0].path).read_bytes(),Path(self.renders[self.p.boards[0].id]).read_bytes())
    def test_official_media_layout(self):
        out=Path(export_project(self.p,self.root/'output',self.renders,audio_files=self.audio))
        data=json.loads(out.read_text())
        self.assertEqual(data['version'],'2.1.0')
        self.assertEqual([p.name for p in sorted((out.parent/'sequence').glob('*.png'))],['00001.png','00002.png','00003.png'])
        for board in data['boards']:
            self.assertNotEqual(board['url'],board['layers']['reference']['url'])
            for name in (board['url'],board['layers']['reference']['url'],board['url'].replace('.png','-thumbnail.png')):
                self.assertTrue((out.parent/'images'/name).is_file())
    def test_never_overwrites(self):
        self.assertRaises(ValueError,export_project,self.p,self.root/"source",self.renders,audio_files=self.audio)
    def test_loss_requires_acknowledgement(self):
        self.p.boards[0].object_name="native"
        self.assertRaises(ValueError,export_project,self.p,self.root/"out",self.renders,audio_files=self.audio)
        self.assertFalse((self.root/"out").exists())
    def test_missing_audio_is_not_silently_dropped(self):
        with self.assertRaises(ValueError):export_project(self.p,self.root/"out",self.renders)
        self.assertFalse((self.root/"out").exists())


    def test_copy_into_existing_parent_preserves_other_files_and_previous_export(self):
        from storyboarder_workspace.interchange.writer import copy_destination
        marker = self.root/'existing.txt'
        marker.write_text('saved')
        self.p.title = 'Boots'
        first = copy_destination(self.p, self.root)
        self.assertEqual(first, self.root/'Boots-Export')
        result = Path(export_project(self.p, first, self.renders, audio_files=self.audio))
        self.assertEqual(result, first/'Boots-Export.storyboarder')
        data = result.read_bytes()
        second = copy_destination(self.p, self.root)
        self.assertEqual(second, self.root/'Boots-Export-2')
        self.p.active.notes = 'New text'
        newer = Path(export_project(self.p, second, self.renders, audio_files=self.audio))
        self.assertEqual(read_project(newer).active.notes, 'New text')
        self.assertEqual(result.read_bytes(), data)
        self.assertEqual(marker.read_text(), 'saved')

    def test_folder_name_and_races(self):
        from storyboarder_workspace.interchange.writer import copy_destination
        self.p.title = '../../My:project?'
        dest = copy_destination(self.p, self.root)
        self.assertEqual(dest.parent, self.root)
        self.assertNotIn(':', dest.name)
        self.assertNotIn('?', dest.name)
        dest.mkdir()
        with self.assertRaisesRegex(ValueError, 'already exists'):
            export_project(self.p, dest, self.renders, audio_files=self.audio)
        self.assertEqual(list(dest.iterdir()), [])
        with self.assertRaisesRegex(ValueError, 'folder'):
            copy_destination(self.p, self.path)
        with self.assertRaisesRegex(ValueError, 'folder'):
            copy_destination(self.p, '')
        self.assertEqual(copy_destination(self.p, self.root/'new'), self.root/'new')

    def test_mp4_passthrough(self):
        # A byte-preservation fixture. The exporter should not transcode media.
        sound = self.root/'attached.MP4'
        sound.write_bytes(b'opaque media payload')
        self.p.active.audio_path = str(sound)
        out = export_project(self.p, self.root/'new', self.renders, audio_files={self.p.active_id: sound})
        reopened = read_project(out)
        audio = Path(reopened.active.audio_path)
        self.assertEqual(audio.suffix, '.mp4')
        self.assertEqual(audio.read_bytes(), sound.read_bytes())
        self.assertEqual(reopened.active.audio_duration_ms, self.p.active.audio_duration_ms)

    def test_invalid_audio_precedes_render_access(self):
        for name, content, message in [('missing.wav', None, 'missing'), ('empty.mp4', b'', 'empty'),
                                       ('bad.xyz', b'invalid', 'unsupported audio format')]:
            audio = self.root/name
            if content is not None:
                audio.write_bytes(content)
            with self.assertRaisesRegex(ValueError, message):
                export_project(self.p, self.root/'out', {}, audio_files={self.p.active_id: audio})
            self.assertFalse((self.root/'out').exists())
