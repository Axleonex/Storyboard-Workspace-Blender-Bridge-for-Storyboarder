import unittest
import tempfile
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.create_demo import create_demo
from storyboarder_workspace.interchange.reader import read_project,safe_path
from storyboarder_workspace.domain.model import Project

class ImportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.path=create_demo(self.root);self.raw=self.path.read_bytes()
    def tearDown(self):self.temp.cleanup()
    def change(self,callback):
        d=json.loads(self.path.read_text());callback(d);self.path.write_text(json.dumps(d));return read_project(self.path)
    def test_import_preserves_source_and_metadata(self):
        p=read_project(self.path)
        self.assertEqual(len(p.boards),3);self.assertEqual(p.boards[0].name,"Arrival")
        self.assertEqual(p.boards[0].audio_duration_ms,500);self.assertEqual(self.path.read_bytes(),self.raw)
        self.assertEqual(Project.loads(p.dumps()).dumps(),p.dumps())
    def test_zero_and_missing_duration_distinct(self):
        p=self.change(lambda d:(d["boards"][0].update(duration=0),d["boards"][1].pop("duration")))
        self.assertEqual(p.boards[0].duration_ms,0);self.assertEqual(p.boards[1].duration_ms,2000)
    def test_duplicate_source_uid_is_not_identity(self):
        p=self.change(lambda d:d["boards"][1].update(uid=d["boards"][0]["uid"]))
        self.assertEqual(len(set(b.id for b in p.boards)),3);self.assertTrue(p.warnings)
    def test_unknown_source_retained(self):
        p=self.change(lambda d:d["boards"][0].update(sg={"data":{"test":1}},custom={"x":2}))
        self.assertEqual(p.boards[0].source["custom"],{"x":2});self.assertTrue(p.warnings)
    def test_missing_art_reported(self):
        p=self.change(lambda d:(d["boards"][0].update(url="missing.png"),d["boards"][0]["layers"]["reference"].update(url="missing.png")))
        self.assertTrue(any("missing" in w for w in p.warnings))
    def test_paths_cannot_escape(self):
        for value in ["../secret","../../secret","C:/secret","/secret","\\\\server\\share","file:secret"]:
            with self.subTest(value=value),self.assertRaises(ValueError):safe_path(self.root,value)
    def test_hidden_bad_layer_not_ignored_by_composite(self):
        with self.assertRaises(ValueError):self.change(lambda d:d["boards"][0]["layers"].update(ink={"url":"../../bad"}))
    def test_bad_duration_rejected(self):
        for value in [-1,True,"hello",float("inf")]:
            with self.subTest(value=value),self.assertRaises(ValueError):self.change(lambda d:d["boards"][0].update(duration=value))
    def test_future_schema_rejected(self):
        p=read_project(self.path);data=json.loads(p.dumps());data["schema"]=99
        with self.assertRaises(ValueError):Project.loads(json.dumps(data))

if __name__=="__main__":unittest.main()

