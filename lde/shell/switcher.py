"""Переключатель окон LDE (Alt+Tab).

Показывает список окон с иконками, рабочим столом и подсказкой клавиш.
Работает мышью (клик по строке) и клавиатурой (Alt+Tab/стрелки/Enter).
"""

from __future__ import annotations

from lde.render import icons
from lde.render.canvas import Canvas


class WindowSwitcher:
    KEY = "switcher"

    def __init__(self, ctx):
        self.ctx = ctx

    def rect(self, width, height):
        theme = self.ctx.theme
        windows = self.ctx.state.windows
        row_h = 62
        w = min(theme.metric("switcher_width"), int(width - 60))
        h = 64 + max(1, min(len(windows), 6)) * row_h + 40
        x0 = int(width / 2 - w / 2)
        y0 = int(height / 2 - h / 2)
        return (x0, y0, x0 + w, y0 + h)

    def render(self, canvas: Canvas, box, hits=None) -> None:
        ctx = self.ctx
        theme = ctx.theme
        state = ctx.state
        layer = hits if hits is not None else ctx.hits
        x0, y0, x1, y1 = [int(v) for v in box]
        radius = theme.metric("radius_large")

        # Затемнение экрана под переключателем.
        canvas.rect((0, 0, state.width, state.height), (0, 0, 0, 90))
        canvas.soft_shadow((x0, y0, x1, y1), radius, theme.color("shadow"), 26, 10)
        canvas.glass((x0, y0, x1, y1), theme, radius)

        pad = 18
        canvas.text((x0 + pad, y0 + pad + 6), "Переключение окон",
                    theme.metric("font_title"), theme.color("text"), bold=True)
        canvas.text((x1 - pad, y0 + pad + 9), "Alt+Tab · Enter · Esc",
                    theme.metric("font_small"), theme.color("text_faint"), anchor="ra")
        canvas.separator(x0 + pad, y0 + pad + 38, x1 - pad, theme)

        top = y0 + pad + 50
        windows = state.windows
        if not windows:
            canvas.text(((x0 + x1) / 2, top + 40), "Нет открытых окон",
                        theme.metric("font_ui"), theme.color("text_dim"), anchor="mm")
            canvas.text(((x0 + x1) / 2, top + 64), "Запустите приложение из меню LDE",
                        theme.metric("font_small"), theme.color("text_faint"), anchor="mm")
            return

        row_h = 62
        max_rows = max(1, int((y1 - top - 34) // row_h))
        first = max(0, min(state.switcher_index - max_rows + 1, len(windows) - max_rows))
        for offset, window in enumerate(windows[first:first + max_rows]):
            index = first + offset
            y = top + offset * row_h
            box_row = (x0 + pad, y, x1 - pad, y + row_h - 6)
            selected = index == state.switcher_index
            if selected:
                canvas.accent_gradient(box_row, 12, theme, 44, 44)
                canvas.rounded(box_row, 12, theme.with_alpha("accent", 90), width=1)
            elif _hover(ctx, "switcher.pick", window["id"]):
                canvas.rounded(box_row, 12, theme.with_alpha("text", 12))
            icon_size = 26
            canvas.rounded((box_row[0] + 12, y + 11, box_row[0] + 12 + 34, y + 45),
                           9, theme.with_alpha("text", 20))
            canvas.icon(icons.resolve(window.get("app_id") or window.get("title", "")),
                        box_row[0] + 19, y + 18, icon_size,
                        theme.color("text"), 1.9)
            text_x = box_row[0] + 60
            canvas.ellipsized((text_x, y + 14), window.get("title", ""),
                              theme.metric("font_ui"), theme.color("text"),
                              box_row[2] - text_x - 120, bold=selected)
            meta = window.get("app_id") or "приложение"
            workspace = window.get("workspace") or ""
            extra = f" · стол {workspace}" if workspace else ""
            canvas.ellipsized((text_x, y + 34), meta + extra, theme.metric("font_small"),
                              theme.color("text_dim"), box_row[2] - text_x - 24)
            if window.get("focused"):
                badge_box = (box_row[2] - 82, y + 16, box_row[2] - 12, y + 38)
                canvas.rounded(badge_box, 11, theme.with_alpha("accent", 70))
                canvas.text(((badge_box[0] + badge_box[2]) / 2,
                             (badge_box[1] + badge_box[3]) / 2),
                            "активно", theme.metric("font_small") - 2,
                            theme.color("text"), anchor="mm")
            ctx.hit(box_row, "switcher.pick", window["id"], hits=layer)

        hint_y = y1 - 24
        canvas.text(((x0 + x1) / 2, hint_y),
                    "Нажмите Escape, чтобы закрыть", theme.metric("font_small"),
                    theme.color("text_faint"), anchor="mm")


def _hover(ctx, action, data) -> bool:
    hover = ctx.state.hover
    return hover is not None and hover == f"{action}:{data}"
