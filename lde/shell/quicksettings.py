"""Быстрые настройки LDE.

Громкость, яркость, тема, обои, переход в полные настройки и питание.
Недоступные функции показаны серым с пояснением — без «мёртвых» кнопок.
"""

from __future__ import annotations

from lde.render import icons, widgets
from lde.render.canvas import Canvas
from lde.shell import wallpaper
from lde.theme import ACCENTS, WALLPAPERS


class QuickSettings:
    KEY = "quick"

    def __init__(self, ctx):
        self.ctx = ctx

    def rect(self, width, height):
        theme = self.ctx.theme
        w = theme.metric("quick_width")
        margin = theme.metric("panel_height") + 8
        h = 470
        x1 = width - 12
        x0 = x1 - w
        if self.ctx.settings.get("panel", "position") == "top":
            y0 = margin
        else:
            y0 = height - margin - h
        return (max(8, x0), max(8, y0), max(8, x0) + w, min(height - 8, y0 + h))

    def render(self, canvas: Canvas, box, hits=None) -> None:
        ctx = self.ctx
        theme = ctx.theme
        state = ctx.state
        layer = hits if hits is not None else ctx.hits
        x0, y0, x1, y1 = [int(v) for v in box]
        radius = theme.metric("radius_large")
        pad = 16

        canvas.soft_shadow((x0, y0, x1, y1), radius, theme.color("shadow"), 22, 8)
        canvas.glass((x0, y0, x1, y1), theme, radius)

        indicators = state.indicators or {}
        # --- шапка: хост и питание ---
        canvas.text((x0 + pad, y0 + pad + 4), _host(), theme.metric("font_title"),
                    theme.color("text"), bold=True)
        canvas.text((x0 + pad, y0 + pad + 28), _session_line(), theme.metric("font_small"),
                    theme.color("text_faint"))

        power_x = x1 - pad - 30
        for icon, action, supported in _power_row(ctx):
            btn = (power_x, y0 + pad, power_x + 30, y0 + pad + 30)
            hovered = _hover(ctx, "power", action) and supported
            if hovered:
                canvas.rounded(btn, 10, theme.with_alpha("danger" if action in ("shutdown", "reboot") else "text", 50))
            color = theme.color("text") if supported else theme.with_alpha("text", 55)
            canvas.icon(icon, btn[0] + 7, btn[1] + 7, 16, color, 1.8)
            if supported:
                ctx.hit(btn, "power", action, hits=layer)
            else:
                ctx.hit(btn, "power.unsupported", (action, icon), hits=layer)
            power_x -= 34

        top = y0 + pad + 58
        # --- громкость ---
        volume = indicators.get("volume")
        top = self._render_slider(canvas, layer, x0 + pad, x1 - pad, top,
                                  "Громкость", "volume",
                                  (volume.value or 0) / 100 if volume and volume.value is not None else 0.0,
                                  volume.available if volume else False,
                                  detail=None if (volume and volume.available) else
                                  "pactl/wpctl не найдены")
        # --- яркость ---
        brightness = indicators.get("brightness")
        top = self._render_slider(canvas, layer, x0 + pad, x1 - pad, top,
                                  "Яркость", "brightness",
                                  (brightness.value or 0) / 100 if brightness and brightness.value is not None else 0.5,
                                  brightness.available if brightness else False,
                                  detail=None if (brightness and brightness.available)
                                  else "нет подсветки в /sys/class/backlight")

        # --- переключатели ---
        top += 4
        dark = ctx.settings.get("theme", "mode") == "dark"
        row = (x0 + pad, top, x1 - pad, top + 34)
        widgets.toggle(canvas, row, theme, dark, "Тёмное оформление")
        ctx.hit(row, "theme.mode", "dark" if not dark else "light", hits=layer)
        top += 40

        # --- акценты ---
        canvas.text((x0 + pad, top + 2), "Акцент", theme.metric("font_small"),
                    theme.color("text_dim"))
        swatch = 26
        sx = x1 - pad - swatch
        for name in reversed(list(ACCENTS)):
            box_sw = (sx - swatch, top - 2, sx, top - 2 + swatch)
            active = ctx.settings.get("theme", "accent") == name
            canvas.circle((box_sw[0] + box_sw[2]) / 2, (box_sw[1] + box_sw[3]) / 2,
                          swatch / 2, (*ACCENTS[name][0], 255))
            if active:
                canvas.circle((box_sw[0] + box_sw[2]) / 2, (box_sw[1] + box_sw[3]) / 2,
                              swatch / 2 + 3, theme.color("text"), 2)
            ctx.hit(box_sw, "theme.accent", name, hits=layer)
            sx -= swatch + 8
        top += 38

        # --- обои ---
        canvas.text((x0 + pad, top + 2), "Обои", theme.metric("font_small"),
                    theme.color("text_dim"))
        thumb_w, thumb_h = 60, 34
        tx = x1 - pad - thumb_w
        for name in reversed(WALLPAPERS):
            box_th = (tx, top + 18, tx + thumb_w, top + 18 + thumb_h)
            image = wallpaper.render(name, thumb_w, thumb_h,
                                     ctx.settings.get("theme", "mode") == "light")
            canvas.paste(image, (box_th[0], box_th[1]))
            active = ctx.settings.get("theme", "wallpaper") == name
            canvas.rounded(box_th, 8, theme.color("text") if active else theme.color("border"),
                           width=2)
            ctx.hit(box_th, "theme.wallpaper", name, hits=layer)
            tx -= thumb_w + 8
        top += 66

        # --- нижние кнопки ---
        bottom = y1 - pad
        settings_box = (x0 + pad, bottom - 36, x0 + pad + 128, bottom)
        widgets.pill(canvas, settings_box, theme, "Настройки", icon="settings",
                     hovered=_hover(ctx, "settings.open", None))
        ctx.hit(settings_box, "settings.open", None, hits=layer)

        restart_box = (settings_box[2] + 8, bottom - 36, settings_box[2] + 8 + 112, bottom)
        widgets.pill(canvas, restart_box, theme, "Оболочка", icon="refresh",
                     hovered=_hover(ctx, "shell.restart", None))
        ctx.hit(restart_box, "shell.restart", None, hits=layer)

        if not state.compositor_connected:
            canvas.text(((x0 + x1) / 2, bottom - 52), "Sway не подключён: команды окон недоступны",
                        theme.metric("font_small") - 1, theme.color("warn"), anchor="mm")

    # --- ползунок с подписью --------------------------------------------
    def _render_slider(self, canvas, layer, x0, x1, top, label, target, value, available, detail=None):
        ctx = self.ctx
        theme = ctx.theme
        size = theme.metric("font_small")
        color = theme.color("text") if available else theme.color("text_faint")
        canvas.icon("volume" if target == "volume" else "brightness",
                    x0, top + 2, 16, color, 1.8)
        canvas.text((x0 + 24, top + 2), label, size, color)
        percent = int(round(max(0.0, min(1.0, value)) * 100))
        canvas.text((x1, top + 2), f"{percent}%", size,
                    color if available else theme.color("text_faint"), anchor="ra")
        slider_box = (x0, top + 24, x1, top + 44)
        widgets.slider(canvas, slider_box, theme, value, enabled=available)
        if available:
            ctx.hit(slider_box, "slider.set", target, cursor="pointer", hits=layer)
        else:
            # Ползунок виден, но неактивен: клик по нему объясняет причину,
            # а не молча игнорируется.
            ctx.hit(slider_box, "slider.unavailable", (target, detail),
                    cursor="not-allowed", hits=layer)
            if detail:
                canvas.text((x0 + 24, top + 46), detail, size - 1,
                            theme.color("text_faint"))
                return top + 70
        return top + 56


def _host() -> str:
    from lde.system import sysinfo

    return sysinfo.hostname()


def _session_line() -> str:
    import os

    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "LDE")
    session = os.environ.get("XDG_SESSION_TYPE", "wayland")
    return f"{desktop} · {session}"


def _power_row(ctx):
    supported = {a: s for a, _l, _i, s, _h in ctx.actions.power_actions()}
    return [
        ("lock", "lock", supported.get("lock", False)),
        ("reboot", "reboot", supported.get("reboot", False)),
        ("shutdown", "shutdown", supported.get("shutdown", False)),
    ]


def _hover(ctx, action, data) -> bool:
    hover = ctx.state.hover
    return hover is not None and hover == f"{action}:{data}"
