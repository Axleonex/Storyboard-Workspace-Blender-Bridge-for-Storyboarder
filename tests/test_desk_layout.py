"""Pure filmstrip geometry: no Blender installation needed."""
import unittest
from types import SimpleNamespace
from storyboarder_workspace.desk.filmstrip import layout, hit_test, page_start, is_strip_area


class DeskFilmstripLayoutTests(unittest.TestCase):
    def test_timeline_width_and_highlight_follow_the_frame_map(self):
        from storyboarder_workspace.domain.model import Project
        from storyboarder_workspace.reference.timing import ranges
        from storyboarder_workspace.desk.filmstrip import timeline_layout

        project = Project()
        intro = project.add('Intro')
        intro.duration_ms = 1500
        intro.audio_duration_ms = 10000
        cut = project.add('Cut')
        cut.duration_ms = 500
        marks = ranges(project, 24)
        geometry = timeline_layout(480, 180, marks, 1, 49, 37)
        intro_card, cut_card = geometry['cards']
        self.assertEqual(intro_card['rect'][0], 0)
        self.assertEqual(intro_card['rect'][2], 360)
        self.assertEqual(cut_card['rect'][0], 360)
        self.assertEqual(cut_card['rect'][2], 120)
        self.assertEqual(geometry['playhead_x'], 360)
        self.assertEqual(geometry['active_id'], cut.id)
        self.assertEqual(hit_test(geometry, 360, cut_card['rect'][1]+1), 1)
        self.assertIsNone(hit_test(geometry, 360, 1))

    def test_timeline_cards_clip_to_zoom_and_skip_zero_exposures(self):
        from storyboarder_workspace.desk.filmstrip import timeline_layout
        marks = [('first', 1, 20), ('zero', 20, 20), ('last', 20, 81)]
        geometry = timeline_layout(300, 140, marks, 15, 30, 20, aspect=9/16)
        self.assertEqual([(card['index'], card['rect'][0], card['rect'][2])
                          for card in geometry['cards']], [(0, 0, 100), (2, 100, 200)])
        self.assertEqual(geometry['active_id'], 'last')
        self.assertEqual(geometry['playhead_x'], 100)
        for card in geometry['cards']:
            x, y, w, h = card['rect']
            ix, iy, iw, ih = card['image']
            self.assertTrue(x <= ix <= ix+iw <= x+w+1e-8)
            self.assertTrue(y <= iy <= iy+ih <= y+h+1e-8)
            self.assertAlmostEqual(iw/ih, 9/16)
        cut_off = timeline_layout(300, 140, marks, 35, 45, 20)
        self.assertEqual(cut_off['active_id'], 'last')
        self.assertIsNone(cut_off['playhead_x'])
        self.assertEqual(cut_off['cards'][0]['rect'][2], 300)

    def test_input_scope_is_only_lowest_timeline_in_owned_desk(self):
        def area(kind, mode, y):
            return SimpleNamespace(type=kind, spaces=SimpleNamespace(active=SimpleNamespace(mode=mode)),
                                   y=y, width=900)
        strip = area('DOPESHEET_EDITOR', 'TIMELINE', 0)
        other_timeline = area('DOPESHEET_EDITOR', 'TIMELINE', 250)
        canvas = area('VIEW_3D', '', 450)
        dope_sheet = area('DOPESHEET_EDITOR', 'DOPESHEET', 700)
        context = SimpleNamespace(workspace={'sb_desk': True}, area=strip,
                                  screen=SimpleNamespace(areas=[strip, other_timeline, canvas, dope_sheet]))
        self.assertTrue(is_strip_area(context))
        for unrelated in (other_timeline, canvas, dope_sheet, None):
            context.area = unrelated
            self.assertFalse(is_strip_area(context))
        context.area = strip
        context.workspace = {'sb_desk': False}
        self.assertFalse(is_strip_area(context))
        context.workspace = None
        self.assertFalse(is_strip_area(context))

    def test_standard_overlay_leaves_room_for_ruler_and_keyframes(self):
        from storyboarder_workspace.desk.filmstrip import timeline_layout
        marks = [('a', 1, 25), ('b', 25, 49)]
        for height in (55, 75, 160, 280):
            geo = timeline_layout(480, height, marks, 1, 49, 25, standard=True)
            self.assertEqual(geo['active_id'], 'b')
            self.assertEqual(geo['playhead_x'], 240)
            self.assertEqual(len(geo['cards']), 2)
            for card in geo['cards']:
                x, y, w, h = card['rect']
                ix, iy, iw, ih = card['image']
                self.assertGreaterEqual(y, 12)
                self.assertLessEqual(h, 80)
                self.assertLessEqual(y+h, height-25)
                self.assertGreater(ih, 0)
                self.assertGreaterEqual(iy, y)
                self.assertLessEqual(iy+ih, y+h)
        self.assertFalse(timeline_layout(480, 30, marks, 1, 49, 25, standard=True)['cards'])

    def test_empty_and_unusable_regions(self):
        for width, height, count in ((0, 100, 3), (100, 0, 3), (800, 100, 0), (-1, 200, 20)):
            self.assertEqual(layout(width, height, count)['cards'], [])

    def test_responsive_cards_and_bounded_offset(self):
        for width in (40, 120, 320, 800, 2000):
            result = layout(width, 180, 30, offset=100)
            self.assertGreater(len(result['cards']), 0)
            self.assertLess(result['offset'], 30)
            for card in result['cards']:
                x, y, w, h = card['rect']
                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(y, 0)
                self.assertLessEqual(x+w, width)
                self.assertLessEqual(y+h, 180)

    def test_click_only_hits_cards(self):
        result = layout(800, 180, 12, offset=4)
        card = result['cards'][0]
        x, y, w, h = card['rect']
        self.assertEqual(hit_test(result, x+w/2, y+h/2), card['index'])
        self.assertIsNone(hit_test(result, -1, 50))
        self.assertIsNone(hit_test(result, 801, 50))
        self.assertIsNone(hit_test(result, 20, 179))
        self.assertIsNone(hit_test(result, 20, 0))

    def test_paging_and_active_reveal(self):
        self.assertEqual(page_start(12, 4, 0, direction=1), 4)
        self.assertEqual(page_start(12, 4, 8, direction=1), 8)
        self.assertEqual(page_start(12, 4, 0, direction=-1), 0)
        self.assertEqual(page_start(12, 4, 0, active=9), 6)
        self.assertEqual(page_start(12, 4, 6, active=7), 6)
        self.assertEqual(page_start(0, 0, 100, active=0), 0)

    def test_dpi_and_portrait_image_rect_remain_inside_card(self):
        for scale in (.75, 1, 2):
            for aspect in (16/9, 9/16):
                result = layout(960, 220, 20, scale=scale, aspect=aspect)
                for card in result['cards']:
                    x, y, w, h = card['rect']; ix, iy, iw, ih = card['image']
                    self.assertGreater(iw, 0); self.assertGreater(ih, 0)
                    self.assertGreaterEqual(ix, x); self.assertGreaterEqual(iy, y)
                    self.assertLessEqual(ix+iw, x+w); self.assertLessEqual(iy+ih, y+h)
                    self.assertAlmostEqual(iw/ih, aspect)


if __name__ == '__main__':
    unittest.main()
