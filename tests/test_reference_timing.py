import unittest
from storyboarder_workspace.domain.model import Project
from storyboarder_workspace.reference.timing import ranges, at_frame, fit_image


class ReferenceTimingTests(unittest.TestCase):
    def test_animation_rate_and_boundary_ownership(self):
        project = Project(fps=24)
        a = project.add('First'); a.duration_ms = 1500
        b = project.add('Second'); b.duration_ms = 2000
        frames = ranges(project, 30)
        self.assertEqual(frames, [(a.id, 1, 46), (b.id, 46, 106)])
        self.assertEqual(project.fps, 24)
        rows = [dict(id=bid, start=s, end=e) for bid, s, e in frames]
        self.assertIsNone(at_frame(rows, 9, 10))
        self.assertEqual(at_frame(rows, 10, 10)['id'], a.id)
        self.assertEqual(at_frame(rows, 54, 10)['id'], a.id)
        self.assertEqual(at_frame(rows, 55, 10)['id'], b.id)
        self.assertIsNone(at_frame(rows, 115, 10))

    def test_zero_duration_ignores_audio_at_fractional_rate(self):
        project = Project()
        a = project.add(); a.duration_ms = 0
        b = project.add(); b.duration_ms = 500; b.audio_duration_ms = 1000
        result = ranges(project, 23.976)
        self.assertEqual(result, [(a.id, 1, 1), (b.id, 1, 13)])
        rows = [dict(id=bid, start=s, end=e) for bid, s, e in result]
        self.assertEqual(at_frame(rows, 1)['id'], b.id)

    def test_thumbnail_contains_landscape_and_portrait(self):
        for aspect in (16/9, 9/16):
            x,y,w,h = fit_image(10, 20, 70, 50, aspect)
            self.assertGreaterEqual(x, 10); self.assertGreaterEqual(y, 20)
            self.assertLessEqual(x+w, 80); self.assertLessEqual(y+h, 70)
            self.assertAlmostEqual(w/h, aspect)
