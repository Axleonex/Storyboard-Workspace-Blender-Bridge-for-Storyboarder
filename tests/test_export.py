import unittest
import tempfile
import json
from pathlib import Path
from scripts.create_demo import create_demo
from storyboarder_workspace.interchange.reader import read_project
from storyboarder_workspace.interchange.writer import export_project
class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.path=create_demo(self.root/"source")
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

