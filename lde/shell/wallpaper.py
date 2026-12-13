"""Обои LDE, генерируемые локально (без файлов и без сети).

Встроенный fullscreen layer-shell клиент рисует фон сам: четыре палитры,
мягкие «сияния» и тонкая сетка. Ничего не скачивается, размер образа не растёт.
"""

from __future__ import annotations

import functools
import math

from PIL import Image, ImageDraw, ImageFilter

from lde.render.canvas import Canvas

# (верхний цвет, нижний цвет, цвет сияний)
_PALETTES = {
    "aurora": ((14, 20, 34), (30, 24, 46), ((64, 210, 198), (86, 118, 236), (120, 90, 220))),
    "dusk": ((20, 18, 32), (46, 26, 40), ((232, 138, 150), (150, 96, 210), (86, 110, 220))),
    "mist": ((28, 34, 44), (44, 52, 62), ((150, 190, 220), (110, 140, 190), (180, 170, 210))),
    "dune": ((34, 26, 22), (54, 40, 30), ((240, 190, 120), (210, 140, 90), (160, 120, 110))),
}

# Светлая тема: обои заметно темнее поверхности панели, иначе интерфейс
# «сливается» с фоном. Это осознанный контраст, а не инверсия тёмной палитры.
_LIGHT_PALETTES = {
    "aurora": ((176, 208, 220), (126, 158, 196), ((64, 210, 198), (86, 118, 236), (120, 90, 220))),
    "dusk": ((214, 186, 206), (150, 138, 186), ((232, 138, 150), (150, 96, 210), (96, 110, 210))),
    "mist": ((196, 208, 222), (150, 164, 182), ((150, 190, 220), (110, 140, 190), (170, 160, 200))),
    "dune": ((226, 206, 178), (176, 152, 124), ((240, 190, 120), (210, 140, 90), (170, 130, 120))),
}


def palette(name: str, light: bool = False):
    source = _LIGHT_PALETTES if light else _PALETTES
    return source.get(name, source["aurora"])


@functools.lru_cache(maxsize=12)
def render(name: str, width: int, height: int, light: bool = False) -> Image.Image:
    """Обои: градиент + два мягких сияния + едва заметная сетка."""
    top, bottom, glows = palette(name, light)
    width, height = max(2, int(width)), max(2, int(height))

    base = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / (height - 1)
        color = tuple(int(round(top[i] + (bottom[i] - top[i]) * t)) for i in range(3))
        draw.line([(0, y), (width, y)], fill=(*color, 255))

    # Сияния рисуются на уменьшенном холсте и растягиваются — быстро и мягко.
    small = (max(8, width // 4), max(8, height // 4))
    glow = Image.new("RGBA", small, (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow, "RGBA")
    spots = [
        (0.22, 0.18, 0.42, glows[0], 120),
        (0.82, 0.32, 0.36, glows[1], 100),
        (0.55, 0.9, 0.5, glows[2], 70),
    ]
    for fx, fy, fr, rgb, alpha in spots:
        cx, cy = small[0] * fx, small[1] * fy
        r = min(small) * fr
        gdraw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*rgb, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(6, min(small) / 8)))
    base.alpha_composite(glow.resize((width, height), Image.BILINEAR))

    # Тонкая сетка-«карта» в правом нижнем углу.
    grid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid, "RGBA")
    step = max(40, int(min(width, height) / 14))
    line_color = (255, 255, 255, 10) if not light else (20, 30, 50, 16)
    for x in range(0, width, step):
        gd.line([(x, 0), (x, height)], fill=line_color)
    for y in range(0, height, step):
        gd.line([(0, y), (width, y)], fill=line_color)
    base.alpha_composite(grid)

    # Виньетка для контраста панели.
    vignette = Image.new("L", small, 0)
    vd = ImageDraw.Draw(vignette)
    vd.ellipse((-small[0] * 0.2, -small[1] * 0.2, small[0] * 1.2, small[1] * 1.2), fill=90)
    vignette = vignette.resize((width, height), Image.BILINEAR).filter(
        ImageFilter.GaussianBlur(radius=max(2, min(width, height) / 120)))
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    strength = 0.55 if not light else 0.7
    mask = vignette.point(lambda v: 255 - int(v * strength))
    if light:
        # В светлой теме затемнение мягче и с синим оттенком.
        overlay = Image.new("RGBA", (width, height), (24, 38, 64, 255))
        darkened = Image.composite(base, overlay, vignette.point(lambda v: 255 - int(v * 0.5)))
        return darkened.convert("RGBA")
    base = Image.composite(base, shadow, mask)
    return base.convert("RGBA")


def draw_on(canvas: Canvas, name: str, light: bool = False) -> None:
    image = render(name, canvas.image.width, canvas.image.height, light)
    canvas.image.paste(image, (0, 0))


# Цвет рабочего стола для превью и миниатюр элементов.
def accent_swatch(name: str):
    return palette(name)[2][0]


def visible_name(name: str) -> str:
    return {
        "aurora": "Аврора",
        "dusk": "Сумерки",
        "mist": "Туман",
        "dune": "Дюны",
    }.get(name, name)


def angle_lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def safe_ratio(value: float) -> float:
    return max(0.0, min(1.0, value)) if not math.isnan(value) else 0.0
