import unittest
from storyboarder_workspace.domain.model import Project
from storyboarder_workspace.playback.timing import boundaries,rate
class TimingTests(unittest.TestCase):
    def test_fractional_rate(self):
        self.assertEqual((rate(23.976).numerator,rate(23.976).denominator),(24000,1001))
    def test_cumulative_projection_preserves_total(self):
        p=Project(fps=23.976)
        for i in range(100):p.add().duration_ms=100
        frames=boundaries(p)
        self.assertEqual(frames[-1][2],241)
        self.assertTrue(all(a[2]==b[1] for a,b in zip(frames,frames[1:])))
    def test_audio_and_zero(self):
        p=Project();a=p.add();a.duration_ms=0;a.audio_duration_ms=500
        self.assertEqual(boundaries(p)[0][1:],(1,13))
        self.assertEqual(boundaries(p,False)[0][1:],(1,1))

