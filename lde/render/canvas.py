"""Canvas — тонкая обёртка над PIL.ImageDraw.

Даёт компонентам интерфейса один набор примитивов: заливка, скруглённые
прямоугольники, градиенты, текст, иконки, тени. Работает поверх RGBA-изображения
Pillow и потому одинаково доступен в Wayland-бэкенде, превью и тестах.

Важно: Pillow не смешивает полупрозрачный цвет с уже нарисованным пикселем
при прямом рисовании. Поэтому все примитивы рисуются на временном слое
размером с ограничивающий прямоугольник и затем накладываются через
``alpha_composite`` — так полупрозрачные панели выглядят предсказуемо.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from . import fonts, icons


class Canvas:
    def __init__(self, image: Image.Image):
        self.image = image.convert("RGBA")
        self.draw = ImageDraw.Draw(self.image, "RGBA")

    # --- жизненный цикл ------------------------------------------------
    @classmethod
    def create(cls, width: int, height: int, fill=(0, 0, 0, 0)) -> "Canvas":
        return cls(Image.new("RGBA", (max(1, int(width)), max(1, int(height))), fill))

    def size(self):
        return self.image.size

    def copy(self) -> "Canvas":
        return Canvas(self.image.copy())

    def resized(self, width: int, height: int) -> "Canvas":
        return Canvas(self.image.resize((max(1, int(width)), max(1, int(height))), Image.LANCZOS))

    def to_png(self, path) -> None:
        self.image.save(path, "PNG")

    def to_rgba_bytes(self) -> bytes:
        return self.image.tobytes("raw", "RGBA")

    # --- внутренний слой ------------------------------------------------
    def _layer(self, box):
        """Слой, покрывающий box (целые координаты, обрезанные по изображению)."""
        x0, y0, x1, y1 = box
        x0 = max(0, int(math.floor(x0)))
        y0 = max(0, int(math.floor(y0)))
        x1 = min(self.image.width, int(math.ceil(x1)))
        y1 = min(self.image.height, int(math.ceil(y1)))
        if x1 <= x0 or y1 <= y0:
            return None
        layer = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        return (x0, y0, ImageDraw.Draw(layer, "RGBA"), layer)

    def _finish(self, layer) -> None:
        if layer is None:
            return
        x0, y0, _draw, image = layer
        self.image.alpha_composite(image, (x0, y0))

    # --- базовые примитивы ---------------------------------------------
    def fill(self, color) -> None:
        """Полная заливка: заменяет содержимое (в том числе непрозрачно)."""
        self.image.paste(Image.new("RGBA", self.image.size, color), (0, 0))
        self.draw = ImageDraw.Draw(self.image, "RGBA")

    def rect(self, box, color, width=0) -> None:
        x0, y0, x1, y1 = _box(box)
        layer = self._layer((x0 - width, y0 - width, x1 + width, y1 + width))
        if layer is None:
            return
        ox, oy, d, _ = layer
        if width:
            d.rectangle((x0 - ox, y0 - oy, x1 - ox, y1 - oy), outline=color, width=int(width))
        else:
            d.rectangle((x0 - ox, y0 - oy, x1 - ox, y1 - oy), fill=color)
        self._finish(layer)

    def rounded(self, box, radius, color, width=0) -> None:
        x0, y0, x1, y1 = _box(box)
        layer = self._layer((x0 - width - 1, y0 - width - 1, x1 + width + 1, y1 + width + 1))
        if layer is None:
            return
        ox, oy, d, _ = layer
        coords = (x0 - ox, y0 - oy, x1 - ox, y1 - oy)
        if width:
            d.rounded_rectangle(coords, radius=radius, outline=color, width=int(width))
        else:
            d.rounded_rectangle(coords, radius=radius, fill=color)
        self._finish(layer)

    def ellipse(self, box, color, width=0) -> None:
        x0, y0, x1, y1 = _box(box)
        layer = self._layer((x0 - width - 1, y0 - width - 1, x1 + width + 1, y1 + width + 1))
        if layer is None:
            return
        ox, oy, d, _ = layer
        coords = (x0 - ox, y0 - oy, x1 - ox, y1 - oy)
        if width:
            d.ellipse(coords, outline=color, width=int(width))
        else:
            d.ellipse(coords, fill=color)
        self._finish(layer)

    def circle(self, cx, cy, r, color, width=0) -> None:
        self.ellipse((cx - r, cy - r, cx + r, cy + r), color, width)

    def line(self, points, color, width=1) -> None:
        if len(points) < 2:
            return
        width = max(1, int(round(width)))
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        layer = self._layer((min(xs) - width, min(ys) - width,
                             max(xs) + width, max(ys) + width))
        if layer is None:
            return
        ox, oy, d, _ = layer
        d.line([(float(p[0]) - ox, float(p[1]) - oy) for p in points],
               fill=color, width=width, joint="curve")
        self._finish(layer)

    def arc(self, box, start, end, color, width=1) -> None:
        x0, y0, x1, y1 = _box(box)
        layer = self._layer((x0 - width - 1, y0 - width - 1, x1 + width + 1, y1 + width + 1))
        if layer is None:
            return
        ox, oy, d, _ = layer
        d.arc((x0 - ox, y0 - oy, x1 - ox, y1 - oy), start=start, end=end,
              fill=color, width=max(1, int(width)))
        self._finish(layer)

    def polygon(self, points, color, outline=None, width=1) -> None:
        if not points:
            return
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        layer = self._layer((min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2))
        if layer is None:
            return
        ox, oy, d, _ = layer
        pts = [(float(p[0]) - ox, float(p[1]) - oy) for p in points]
        d.polygon(pts, fill=color)
        if outline:
            d.line(pts + [pts[0]], fill=outline, width=max(1, int(width)))
        self._finish(layer)

    # --- градиенты ------------------------------------------------------
    def vertical_gradient(self, box, start, end, radius: float = 0.0) -> None:
        self._gradient(box, start, end, radius, vertical=True)

    def horizontal_gradient(self, box, start, end, radius: float = 0.0) -> None:
        self._gradient(box, start, end, radius, vertical=False)

    def _gradient(self, box, start, end, radius, vertical):
        x0, y0, x1, y1 = _box(box)
        w, h = max(1, int(round(x1 - x0))), max(1, int(round(y1 - y0)))
        grad = Image.new("RGBA", (w, h))
        pixels = grad.load()
        n = h if vertical else w
        for i in range(n):
            t = i / max(1, n - 1)
            color = tuple(int(round(start[c] + (end[c] - start[c]) * t)) for c in range(4))
            if vertical:
                for x in range(w):
                    pixels[x, i] = color
            else:
                for y in range(h):
                    pixels[i, y] = color
        if radius:
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
            self.image.paste(grad, (int(x0), int(y0)), mask)
        else:
            self.image.alpha_composite(grad, (int(x0), int(y0)))

    # --- текст ----------------------------------------------------------
    def text(self, xy, text, size, color, bold=False, anchor="la") -> tuple:
        if not text:
            return (0, 0, 0, 0)
        f = fonts.font(size, bold)
        width = max(2, int(self.draw.textlength(text, font=f)) + 8)
        height = max(2, int(size * 1.8))
        # Ограничивающий слой с запасом по всем направлениям от точки привязки.
        layer = self._layer((xy[0] - width, xy[1] - height, xy[0] + width, xy[1] + height))
        if layer is None:
            return (0, 0, 0, 0)
        ox, oy, d, _ = layer
        pos = (float(xy[0]) - ox, float(xy[1]) - oy)
        d.text(pos, text, font=f, fill=color, anchor=anchor)
        self._finish(layer)
        try:
            return self.draw.textbbox((float(xy[0]), float(xy[1])), text, font=f, anchor=anchor)
        except ValueError:
            return (0, 0, 0, 0)

    def text_width(self, text, size, bold=False) -> int:
        return fonts.text_width(text, size, bold)

    def ellipsized(self, xy, text, size, color, max_width, bold=False, anchor="la"):
        return self.text(xy, fonts.ellipsize(text, max_width, size, bold), size, color, bold, anchor)

    # --- изображения и иконки -------------------------------------------
    def paste(self, image, xy) -> None:
        self.image.alpha_composite(image.convert("RGBA"), (int(xy[0]), int(xy[1])))

    def icon(self, name, x, y, size, color, width=2.0) -> None:
        icons.draw(self, name, x, y, size, color, width)

    # --- тени -----------------------------------------------------------
    def soft_shadow(self, box, radius, color, spread: int = 14, offset: int = 4) -> None:
        """Мягкая тень: считается в 1/4 разрешения и растягивается.

        Такой способ в 10–20 раз дешевле десятков вложенных скруглений и на
        глаз неотличим: тень и должна быть размытой.
        """
        x0, y0, x1, y1 = _box(box)
        r, g, b, a = color
        pad = int(spread)
        width = int(x1 - x0) + pad * 2
        height = int(y1 - y0) + pad * 2
        if width <= 0 or height <= 0 or a <= 0:
            return
        factor = 4 if max(width, height) > 120 else 2
        small_size = (max(2, width // factor), max(2, height // factor))
        small = Image.new("RGBA", small_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(small)
        scale = small_size[0] / width
        draw.rounded_rectangle(
            (
                (pad * scale),
                (pad * scale) + offset * scale * 0.5,
                (pad + (x1 - x0)) * scale,
                (pad + (y1 - y0)) * scale + offset * scale * 0.5,
            ),
            radius=max(1, int(radius * scale)),
            fill=(r, g, b, a),
        )
        from PIL import ImageFilter

        small = small.filter(ImageFilter.GaussianBlur(radius=max(1, spread * scale * 0.5)))
        big = small.resize((width, height), Image.BILINEAR)
        self.image.alpha_composite(
            big, (int(x0) - pad, int(y0) - pad)
        )

    def draw_rounded(self, box, radius, color) -> None:
        self.rounded(box, radius, color)

    # --- составные элементы оболочки ------------------------------------
    def panel_surface(self, box, radius, theme, border=True) -> None:
        x0, y0, x1, y1 = _box(box)
        self.rounded((x0, y0, x1, y1), radius, theme.color("surface"))
        if border:
            self.rounded((x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5), radius,
                         theme.color("border"), width=1)

    def accent_gradient(self, box, radius, theme, start_alpha=255, end_alpha=255) -> None:
        start, end = theme.gradient(start_alpha, end_alpha)
        self.horizontal_gradient(box, start, end, radius)

    def separator(self, x0, y, x1, theme) -> None:
        self.line([(x0, y), (x1, y)], theme.color("border"), 1)

    def glass(self, box, theme, radius=None) -> None:
        """Стеклянная карточка: подложка + контур + блик сверху."""
        x0, y0, x1, y1 = _box(box)
        radius = theme.metric("radius_large") if radius is None else radius
        self.panel_surface((x0, y0, x1, y1), radius, theme)
        self.rounded(
            (x0 + 1, y0 + 1, x1 - 1, y0 + 1 + radius),
            radius,
            theme.with_alpha("text", 12 if theme.mode == "dark" else 20),
        )


def _box(box):
    x0, y0, x1, y1 = box
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    return (float(x0), float(y0), float(x1), float(y1))


def rotate_point(x, y, angle):
    ca, sa = math.cos(angle), math.sin(angle)
    return x * ca - y * sa, x * sa + y * ca
