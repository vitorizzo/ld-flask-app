"""Render product labels for the Brother VC-500W IPP image interface."""
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


DPI = 320
LABEL_LENGTH_MM = 70.0
LABEL_WIDTH_MM = 25.4
TRAILING_SAFE_MM = 3.0
RED = '#CE1720'
BLACK = '#000000'
WHITE = '#FFFFFF'


def _font(size, bold=True):
    candidates = (
        Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),
        Path('/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf'),
        Path('C:/Windows/Fonts/arialbd.ttf' if bold else 'C:/Windows/Fonts/arial.ttf'),
    )
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default(size=size)


def _fit_font(draw, text, maximum, max_width):
    size = maximum
    while size > 12:
        font = _font(size)
        if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
            return font
        size -= 2
    return _font(12)


def _price_text(value):
    raw = str(value).strip().replace(',', '.')
    try:
        amount = Decimal(raw)
    except (InvalidOperation, ValueError):
        return str(value)
    return f'€ {amount:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def render_label_png(label, layout='normale'):
    """Return a portrait PNG whose artwork reads landscape on a 70 x 25 mm roll.

    The printed artwork ends 3 mm before the cut edge. Red fields have a
    0.5 mm black outline and text has a 1 mm safety inset. The page remains
    70 mm long for the VC-500W roll.
    """
    if layout not in ('catalogo', 'normale'):
        raise ValueError('Layout etichetta non valido.')
    width = round(LABEL_LENGTH_MM * DPI / 25.4)
    height = round(LABEL_WIDTH_MM * DPI / 25.4)
    px = lambda mm: round(mm * DPI / 25.4)
    border = px(0.5)
    safe_tail = px(TRAILING_SAFE_MM)
    page = Image.new('RGB', (width, height), WHITE)
    draw = ImageDraw.Draw(page)

    # Keep the right-hand size panel 2 mm inside the physical cut edge.
    rail_width = px(9.35)
    rail_right = width - safe_tail
    rail_left = rail_right - rail_width
    rail_rect = (rail_left, border, rail_right - 1, height - border - 1)
    draw.rectangle(rail_rect, fill=RED, outline=BLACK, width=border)

    # Top rows stay white; price sits in the red lower panel.
    price_left, price_top = px(0.7), px(16.2)
    price_right = rail_left
    price_bottom = height - px(0.7)
    price_rect = (price_left, price_top, price_right - 1, price_bottom - 1)
    draw.rectangle(price_rect, fill=RED, outline=BLACK, width=border)

    text_left = px(2.4)
    text_right = price_right - px(1.0)
    row_positions = (px(0.1), px(4.9), px(9.8))
    for key, y in zip(('riga_1', 'riga_2', 'riga_3'), row_positions):
        text = str(label.get(key) or '')
        if not text:
            continue
        font = _fit_font(draw, text, px(4.25), text_right - px(1.5))
        draw.text((text_left, y), text, font=font, fill=BLACK)

    price = _price_text(label.get('prezzo', ''))
    price_draw = ImageDraw.Draw(page)
    price_font = _fit_font(price_draw, price, px(7.5), price_right - price_left - 2 * border - px(2))
    bbox = price_draw.textbbox((0, 0), price, font=price_font)
    text_width, text_height = bbox[2] - bbox[0], bbox[3] - bbox[1]
    price_draw.text((price_left + (price_right - price_left - text_width) // 2,
                     price_top + (price_bottom - price_top - text_height) // 2 - bbox[1]),
                    price, font=price_font, fill=BLACK)

    size_text = str(label.get('riga_4') or '')
    if size_text:
        rail_height = height - 2 * border
        text_font = _fit_font(draw, size_text, px(4.8), rail_height - 2 * border)
        text_layer = Image.new('RGBA', (rail_height, rail_width - 2 * border), (255, 255, 255, 0))
        text_draw = ImageDraw.Draw(text_layer)
        text_box = text_draw.textbbox((0, 0), size_text, font=text_font)
        text_draw.text(((text_layer.width - (text_box[2] - text_box[0])) // 2,
                        (text_layer.height - (text_box[3] - text_box[1])) // 2 - text_box[1]),
                       size_text, font=text_font, fill=BLACK)
        text_layer = text_layer.rotate(90, expand=True, resample=Image.Resampling.BICUBIC)
        page.paste(text_layer, (rail_left + border,
                                border + (rail_height - text_layer.height) // 2), text_layer)

    # The printer's roll is portrait in IPP coordinates; rotate the raster so
    # the 70 mm artwork reads left-to-right after it exits the printer.
    portrait = page.transpose(Image.Transpose.ROTATE_270)
    result = BytesIO()
    portrait.save(result, format='PNG', dpi=(DPI, DPI))
    result.seek(0)
    return result
