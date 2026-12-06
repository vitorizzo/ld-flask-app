import unittest
from decimal import Decimal
from unittest.mock import patch

from PIL import Image
from tools.product_label_raster import _price_text, render_label_png


class ProductLabelRasterTests(unittest.TestCase):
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
