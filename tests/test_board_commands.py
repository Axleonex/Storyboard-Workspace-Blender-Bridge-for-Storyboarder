import unittest
from storyboarder_workspace.domain.model import Project
class CommandTests(unittest.TestCase):
    def test_independent_duplicate(self):
        p=Project();a=p.add();a.notes="original";a.source={"deep":{"v":1}}
        b=p.duplicate(a.id);b.notes="changed";b.source["deep"]["v"]=2
        self.assertNotEqual(a.id,b.id);self.assertEqual(a.notes,"original");self.assertEqual(a.source["deep"]["v"],1)
    def test_order_not_identity(self):
        p=Project();a=p.add("A");b=p.add("B");p.move(b.id,-1)
        self.assertEqual([x.id for x in p.boards],[b.id,a.id]);self.assertEqual(p.active.id,b.id)
    def test_invalid_identity_not_guessed(self):
        p=Project();a=p.add();p.boards.append(a)
        with self.assertRaises(ValueError):p.validate()
    def test_empty_document_roundtrip(self):
        p=Project();self.assertEqual(Project.loads(p.dumps()).id,p.id)

