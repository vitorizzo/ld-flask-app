import unittest
from decimal import Decimal
from unittest.mock import patch

from PIL import Image
from tools.product_label_raster import _font, _price_text, render_label_png


class ProductLabelRasterTests(unittest.TestCase):
    def test_missing_condensed_font_uses_installed_unicode_bold(self):
        # Production has DejaVuSans-Bold, but not DejaVuSansCondensed-Bold.
        # Pillow's built-in Aileron fallback renders Italian accents as tofu.
        with patch('tools.product_label_raster.Path.is_file',
                   lambda path: path.as_posix() == '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'), \
                patch('tools.product_label_raster.ImageFont.truetype') as truetype, \
                patch('tools.product_label_raster.ImageFont.load_default') as default:
            self.assertIs(_font(55, 'gill'), truetype.return_value)
            self.assertEqual(truetype.call_args.args[0].replace('\\', '/'),
                             '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
            self.assertEqual(truetype.call_args.args[1], 55)
            default.assert_not_called()

    def test_italian_accents_have_distinct_glyphs(self):
        for family in ('gill', 'berlin', 'rockwell'):
            font = _font(55, family)
            missing = bytes(font.getmask('\u0378'))
            for char in '\u00e0\u00e8\u00e9\u00ec\u00f2\u00f9\u00c0\u00c8\u00c9\u00cc\u00d2\u00d9':
                with self.subTest(family=family, char=char):
                    self.assertNotEqual(bytes(font.getmask(char)), missing)

    def test_catalog_background_text_and_outlines(self):
        label = {'riga_1': 'CATALOGO', 'riga_2': 'PROVA', 'riga_3': 'VINO', 'prezzo': '12.50'}
        for layout, background, outline in [('catalogo', (0, 0, 0), (255, 255, 255)),
                                             ('normale', (255, 255, 255), (0, 0, 0))]:
            with Image.open(render_label_png(label, layout)) as image:
                landscape = image.transpose(Image.Transpose.ROTATE_90)
                self.assertEqual(landscape.getpixel((0, 0)), background)
                # Center of the price panel's top border after uniform inset.
                self.assertEqual(landscape.getpixel((117, 202)), outline)
                top_colors = set(landscape.crop((60, 12, 680, 190)).getdata())
                self.assertIn((255, 255, 255), top_colors)
                self.assertIn((0, 0, 0), top_colors)
                self.assertNotIn((206, 23, 32), top_colors)

    def test_italian_currency(self):
        for value, expected in [('0', '\u20ac0,00'), ('12.5', '\u20ac12,50'),
                                (Decimal('1234.56'), '\u20ac1.234,56'),
                                ('1234567.89', '\u20ac1.234.567,89')]:
            with self.subTest(value=value):
                self.assertEqual(_price_text(value), expected)

    def test_reversed_vertical_text_keeps_printer_page_size(self):
        original_rotate = Image.Image.rotate
        angles = []

        def rotate(image, angle, *args, **kwargs):
            angles.append(angle)
            return original_rotate(image, angle, *args, **kwargs)

        for layout in ('normale', 'catalogo'):
            with patch.object(Image.Image, 'rotate', rotate):
                output = render_label_png({'riga_1': 'Vino', 'riga_4': '75 cl',
                                           'prezzo': Decimal('1234.56')}, layout)
            with Image.open(output) as image:
                self.assertEqual(image.size, (320, 882))
                self.assertEqual(image.format, 'PNG')
        self.assertEqual(angles, [270, 270])


if __name__ == '__main__':
    unittest.main()
