"""Render product labels for the Brother VC-500W IPP image interface."""
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


DPI = 320
LABEL_LENGTH_MM = 70.0
LABEL_WIDTH_MM = 25.4
TRAILING_SAFE_MM = 4.0
RED = '#CE1720'
BLACK = '#000000'
WHITE = '#FFFFFF'


def _font(size, family='gill'):
    candidates = {
        'gill': (
            Path('/usr/share/fonts/truetype/msttcorefonts/GillSansUltraBoldCondensed.ttf'),
            Path('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'),
            Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
            Path('C:/Windows/Fonts/GILLUBCD.TTF'),
        ),
        'berlin': (
            Path('/usr/share/fonts/truetype/msttcorefonts/BerlinSansFBDemi.ttf'),
            Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
            Path('C:/Windows/Fonts/BRLNSDB.TTF'),
        ),
        'rockwell': (
            Path('/usr/share/fonts/truetype/msttcorefonts/RockwellExtraBold.ttf'),
            Path('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'),
            Path('C:/Windows/Fonts/ROCKEB.TTF'),
        ),
    }[family]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default(size=size)


def _fit_font(draw, text, maximum, max_width, family='gill', minimum=12):
    size = maximum
    while size > minimum:
        font = _font(size, family)
        if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
            return font
        size -= 1
    return _font(minimum, family)


def _draw_shadowed(draw, xy, text, font, shadow_offset):
    x, y = xy
    draw.text((x + shadow_offset, y + shadow_offset), text, font=font, fill=BLACK)
    draw.text((x, y), text, font=font, fill=WHITE)


def _price_text(value):
    raw = str(value).strip().replace(',', '.')
    try:
        amount = Decimal(raw)
    except (InvalidOperation, ValueError):
        return str(value)
    return chr(0x20ac) + f'{amount:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def render_label_png(label, layout='normale'):
    """Return a portrait PNG whose artwork reads landscape on a 70 x 25 mm roll.

    The printed artwork ends 4 mm before the cut edge. Red fields have a
    0.5 mm outline (white for Catalogo). Text starts 3.4 mm from the leading edge and the
    artwork ends 4 mm before the trailing cut. The page remains 70 mm long.
    """
    if layout not in ('catalogo', 'normale'):
        raise ValueError('Layout etichetta non valido.')
    width = round(LABEL_LENGTH_MM * DPI / 25.4)
    height = round(LABEL_WIDTH_MM * DPI / 25.4)
    px = lambda mm: round(mm * DPI / 25.4)
    border = px(0.5)
    safe_tail = px(TRAILING_SAFE_MM)
    background = BLACK if layout == 'catalogo' else WHITE
    outline = WHITE if layout == 'catalogo' else BLACK
    page = Image.new('RGB', (width, height), background)
    draw = ImageDraw.Draw(page)

    # Keep the right-hand size panel 4 mm inside the physical cut edge.
    rail_width = px(9.35)
    rail_right = width - safe_tail
    rail_left = rail_right - rail_width
    rail_rect = (rail_left, border, rail_right - 1, height - border - 1)
    draw.rectangle(rail_rect, fill=RED)
    draw.line((rail_left, border, rail_right - 1, border), fill=outline, width=border)
    draw.line((rail_right - 1, border, rail_right - 1, height - border - 1), fill=outline, width=border)
    draw.line((rail_left, height - border - 1, rail_right - 1, height - border - 1), fill=outline, width=border)
    if layout == 'catalogo':
        draw.line((rail_left - 1, border, rail_left - 1, height - border - 1), fill=outline, width=border)

    # Top rows use the layout background; price sits in the red lower panel.
    price_left, price_top = px(0.7), px(16.2)
    price_right = rail_left
    price_bottom = height - px(0.7)
    price_rect = (price_left, price_top, price_right - 1, price_bottom - 1)
    draw.rectangle(price_rect, fill=RED)
    draw.line((price_left, price_top, price_right - 1, price_top), fill=outline, width=border)
    draw.line((price_left, price_bottom - 1, price_right - 1, price_bottom - 1), fill=outline, width=border)
    draw.line((price_left, price_top, price_left, price_bottom - 1), fill=outline, width=border)
    # One shared divider: both red fields meet on the same 0.5 mm stroke.
    draw.line((price_right - 1, price_top, price_right - 1, price_bottom - 1), fill=outline, width=border)

    text_left = px(3.4)
    text_right = price_right - px(1.0)
    row_positions = (px(0.1), px(4.9), px(9.8))
    for key, y in zip(('riga_1', 'riga_2', 'riga_3'), row_positions):
        text = str(label.get(key) or '')
        if not text:
            continue
        font = _fit_font(draw, text, px(12 * 25.4 / 72), text_right - px(1.5), 'gill', px(7 * 25.4 / 72))
        if layout == 'catalogo':
            draw.text((text_left + px(0.35), y), text, font=font, fill=WHITE)
        else:
            draw.text((text_left + px(0.35), y), text, font=font, fill=BLACK)

    price = _price_text(label.get('prezzo', ''))
    price_draw = ImageDraw.Draw(page)
    price_font = _fit_font(price_draw, price, px(21 * 25.4 / 72), price_right - price_left - 2 * border - px(2), 'rockwell', px(14 * 25.4 / 72))
    bbox = price_draw.textbbox((0, 0), price, font=price_font)
    text_width, text_height = bbox[2] - bbox[0], bbox[3] - bbox[1]
    price_x = price_left + (price_right - price_left - text_width) // 2
    price_y = price_top + (price_bottom - price_top - text_height) // 2 - bbox[1]
    _draw_shadowed(price_draw, (price_x, price_y), price, price_font, max(1, px(0.2)))

    size_text = str(label.get('riga_4') or '')
    if size_text:
        rail_height = height - 2 * border
        text_font = _fit_font(draw, size_text, px(20 * 25.4 / 72), rail_height - 2 * border, 'berlin', px(12 * 25.4 / 72))
        text_layer = Image.new('RGBA', (rail_height, rail_width - 2 * border), (255, 255, 255, 0))
        text_draw = ImageDraw.Draw(text_layer)
        text_box = text_draw.textbbox((0, 0), size_text, font=text_font)
        text_x = (text_layer.width - (text_box[2] - text_box[0])) // 2
        text_y = (text_layer.height - (text_box[3] - text_box[1])) // 2 - text_box[1]
        _draw_shadowed(text_draw, (text_x, text_y), size_text, text_font, max(1, px(0.2)))
        text_layer = text_layer.rotate(270, expand=True, resample=Image.Resampling.BICUBIC)
        text_layer.thumbnail((rail_width - 2 * border, rail_height - 2 * border), Image.Resampling.LANCZOS)
        page.paste(text_layer, (rail_left + (rail_width - text_layer.width) // 2,
                                border + (rail_height - text_layer.height) // 2), text_layer)

    # Keep the artwork inside the stock by scaling it uniformly and centering
    # it on the unchanged 70 x 25.4 mm page.
    artwork_size = (round(width * 0.95), round(height * 0.95))
    artwork = page.resize(artwork_size, Image.Resampling.LANCZOS)
    inset_page = Image.new('RGB', (width, height), background)
    inset_page.paste(artwork, ((width - artwork.width) // 2,
                               (height - artwork.height) // 2))
    page = inset_page

    # The printer's roll is portrait in IPP coordinates; rotate the raster so
    # the 70 mm artwork reads left-to-right after it exits the printer.
    portrait = page.transpose(Image.Transpose.ROTATE_270)
    result = BytesIO()
    portrait.save(result, format='PNG', dpi=(DPI, DPI))
    result.seek(0)
    return result
