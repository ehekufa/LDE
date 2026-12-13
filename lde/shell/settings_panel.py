"""«LDE Настройки» — панель настроек внутри оболочки.

Разделы: Оформление, Панель, Поведение, Система. Все переключатели
немедленно применяются и сохраняются в ~/.config/lde/settings.json.
"""

from __future__ import annotations

from lde.render import icons, widgets
from lde.render.canvas import Canvas
from lde.shell import wallpaper
from lde.system import sysinfo
from lde.theme import ACCENTS, WALLPAPERS

SECTIONS = (
    ("theme", "Оформление", "palette"),
    ("panel", "Панель", "display"),
    ("behavior", "Поведение", "settings"),
    ("system", "Система", "info"),
)


class SettingsPanel:
    KEY = "settings"

    def __init__(self, ctx):
        self.ctx = ctx
        self.scroll = 0

    def rect(self, width, height):
        theme = self.ctx.theme
        w = min(theme.metric("settings_width"), int(width - (100 if width > 900 else 24)))
        h = min(theme.metric("settings_height"), int(height - 80))
        x0 = int(width / 2 - w / 2)
        y0 = int(height / 2 - h / 2)
        return (x0, y0, x0 + w, y0 + h)

    # --- отрисовка -------------------------------------------------------
    def render(self, canvas: Canvas, box, hits=None) -> None:
        ctx = self.ctx
        theme = ctx.theme
        state = ctx.state
        layer = hits if hits is not None else ctx.hits
        x0, y0, x1, y1 = [int(v) for v in box]
        radius = theme.metric("radius_large")

        canvas.rect((0, 0, state.width, state.height), (0, 0, 0, 70))
        canvas.soft_shadow((x0, y0, x1, y1), radius, theme.color("shadow"), 28, 10)
        canvas.glass((x0, y0, x1, y1), theme, radius)

        pad = 18
        # Шапка
        canvas.icon("settings", x0 + pad, y0 + pad, 22, theme.color("accent"), 2.0)
        canvas.text((x0 + pad + 32, y0 + pad + 2), "LDE Настройки",
                    theme.metric("font_large"), theme.color("text"), bold=True)
        canvas.text((x0 + pad + 32, y0 + pad + 30),
                    "Изменения применяются сразу и сохраняются в ~/.config/lde/settings.json",
                    theme.metric("font_small"), theme.color("text_faint"))
        close_box = (x1 - pad - 32, y0 + pad, x1 - pad, y0 + pad + 32)
        if _hover(ctx, "settings.close", None):
            canvas.rounded(close_box, 10, theme.with_alpha("text", 18))
        canvas.icon("close", close_box[0] + 8, close_box[1] + 8, 16,
                    theme.color("text"), 2.0)
        ctx.hit(close_box, "settings.close", None, hits=layer)
        canvas.separator(x0 + pad, y0 + pad + 56, x1 - pad, theme)

        # Слева — разделы
        side_top = y0 + pad + 70
        side_w = 168
        for index, (key, label, icon) in enumerate(SECTIONS):
            row = (x0 + pad, side_top + index * 44, x0 + pad + side_w, side_top + index * 44 + 38)
            active = state.settings_section == key
            if active:
                canvas.rounded(row, 11, theme.with_alpha("text", 24))
                canvas.rounded((row[0], row[1] + 8, row[0] + 3, row[3] - 8), 2,
                               theme.color("accent"))
            elif _hover(ctx, "settings.tab", key):
                canvas.rounded(row, 11, theme.with_alpha("text", 12))
            canvas.icon(icon, row[0] + 12, (row[1] + row[3]) / 2 - 9, 18,
                        theme.color("text") if active else theme.color("text_dim"), 1.9)
            canvas.text((row[0] + 40, (row[1] + row[3]) / 2), label,
                        theme.metric("font_ui"),
                        theme.color("text") if active else theme.color("text_dim"),
                        bold=active, anchor="lm")
            ctx.hit(row, "settings.tab", key, hits=layer)

        # Справа — содержимое
        content_x0 = x0 + pad + side_w + 18
        content_x1 = x1 - pad
        content_top = y0 + pad + 70
        content_bottom = y1 - pad
        renderer = {
            "theme": self._render_theme,
            "panel": self._render_panel,
            "behavior": self._render_behavior,
            "system": self._render_system,
        }.get(state.settings_section, self._render_theme)

        # Содержимое рисуется в отдельный слой и обрезается по области:
        # длинные разделы не вылезают за карточку.
        content_w = max(1, content_x1 - content_x0)
        content_h = max(1, content_bottom - content_top)
        inner = Canvas.create(content_w, content_h)
        inner_hits = _OffsetHits(layer, content_x0, content_top)
        renderer(inner, inner_hits, 0, 0, content_w, content_h)
        canvas.paste(inner.image, (content_x0, content_top))
        layer.hits.extend(inner_hits.pending)

    # --- Оформление ------------------------------------------------------
    def _render_theme(self, canvas, layer, x0, top, x1, bottom):
        ctx = self.ctx
        theme = ctx.theme
        size = theme.metric("font_ui")
        y = top

        widgets.section_label(canvas, (x0, y), theme, "Тема")
        y += 22
        mode = ctx.settings.get("theme", "mode")
        for index, (value, label, icon) in enumerate(
                (("dark", "Тёмная", "moon"), ("light", "Светлая", "sun"))):
            box = (x0 + index * 152, y, x0 + index * 152 + 142, y + 74)
            active = mode == value
            canvas.rounded(box, 14, theme.color("surface_raised"))
            if active:
                canvas.rounded(box, 14, theme.color("accent"), width=2)
            preview = (box[0] + 12, box[1] + 12, box[2] - 12, box[1] + 44)
            if value == "dark":
                canvas.rounded(preview, 8, (22, 26, 37, 255))
                canvas.rounded((preview[0] + 6, preview[1] + 6, preview[0] + 34, preview[3] - 6),
                               5, (86, 118, 236, 255))
            else:
                canvas.rounded(preview, 8, (244, 246, 251, 255))
                canvas.rounded((preview[0] + 6, preview[1] + 6, preview[0] + 34, preview[3] - 6),
                               5, (86, 118, 236, 255))
            canvas.text((box[0] + 14, box[3] - 18), label, size,
                        theme.color("text"), anchor="lm")
            if active:
                canvas.circle(box[2] - 18, box[1] + 18, 9, theme.color("accent"))
                canvas.icon("check", box[2] - 25, box[1] + 11, 14,
                            theme.on_accent(), 2.2)
            ctx.hit(box, "theme.mode", value, hits=layer)
        y += 88

        widgets.section_label(canvas, (x0, y), theme, "Акцентный цвет")
        y += 24
        for index, (name, _label) in enumerate(_accent_list()):
            box = (x0 + index * 46, y, x0 + index * 46 + 38, y + 38)
            canvas.circle((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 15,
                          (*ACCENTS[name][0], 255))
            canvas.circle((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 15,
                          (*ACCENTS[name][1], 120), width=2)
            if ctx.settings.get("theme", "accent") == name:
                canvas.circle((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 19,
                              theme.color("text"), 2)
            ctx.hit(box, "theme.accent", name, hits=layer)
        y += 52

        widgets.section_label(canvas, (x0, y), theme, "Обои")
        y += 24
        thumb_w, thumb_h = 92, 56
        per_row = max(1, int((x1 - x0) // (thumb_w + 12)))
        for index, name in enumerate(WALLPAPERS):
            col, row = index % per_row, index // per_row
            box = (x0 + col * (thumb_w + 12), y + row * (thumb_h + 34),
                   x0 + col * (thumb_w + 12) + thumb_w, y + row * (thumb_h + 34) + thumb_h)
            image = wallpaper.render(name, thumb_w, thumb_h, theme.mode == "light")
            canvas.rounded(box, 10, theme.color("surface_raised"))
            canvas.paste(image, (box[0], box[1]))
            active = ctx.settings.get("theme", "wallpaper") == name
            canvas.rounded(box, 10, theme.color("accent") if active else theme.color("border"),
                           width=2)
            canvas.text(((box[0] + box[2]) / 2, box[3] + 10), wallpaper.visible_name(name),
                        theme.metric("font_small"),
                        theme.color("text") if active else theme.color("text_dim"), anchor="mm")
            ctx.hit(box, "theme.wallpaper", name, hits=layer)
        rows = (len(WALLPAPERS) + per_row - 1) // per_row
        y += rows * (thumb_h + 34) + 8

        widgets.section_label(canvas, (x0, y), theme, "Масштаб интерфейса")
        y += 22
        scale = float(ctx.settings.get("theme", "scale"))
        canvas.text((x1, y + 2), f"{scale:.2f}×", size, theme.color("text"), anchor="ra")
        slider_box = (x0, y + 18, x1, y + 38)
        widgets.slider(canvas, slider_box, theme, (scale - 0.75) / 1.0)
        ctx.hit(slider_box, "slider.set", "scale", hits=layer)

    # --- Панель ----------------------------------------------------------
    def _render_panel(self, canvas, layer, x0, top, x1, bottom):
        ctx = self.ctx
        theme = ctx.theme
        size = theme.metric("font_ui")
        y = top

        widgets.section_label(canvas, (x0, y), theme, "Расположение")
        y += 24
        position = ctx.settings.get("panel", "position")
        for index, (value, label, icon) in enumerate(
                (("top", "Сверху", "chevron-down"), ("bottom", "Снизу", "chevron-down"))):
            box = (x0 + index * 152, y, x0 + index * 152 + 142, y + 54)
            active = position == value
            canvas.rounded(box, 12, theme.color("surface_raised"))
            if active:
                canvas.rounded(box, 12, theme.color("accent"), width=2)
            bar = (box[0] + 12, box[1] + 10, box[2] - 12, box[1] + 20)
            if value == "top":
                canvas.rounded(bar, 4, theme.color("accent"))
                canvas.rounded((box[0] + 12, box[1] + 26, box[2] - 12, box[1] + 44), 4,
                               theme.with_alpha("text", 18))
            else:
                canvas.rounded((box[0] + 12, box[1] + 10, box[2] - 12, box[1] + 28), 4,
                               theme.with_alpha("text", 18))
                canvas.rounded((box[0] + 12, box[1] + 34, box[2] - 12, box[1] + 44), 4,
                               theme.color("accent"))
            ctx.hit(box, "panel.position", value, hits=layer)
            canvas.text(((box[0] + box[2]) / 2, box[3] + 12), label, size,
                        theme.color("text") if active else theme.color("text_dim"),
                        anchor="mm")
        y += 92

        widgets.section_label(canvas, (x0, y), theme, "Элементы панели")
        y += 26
        items = (
            ("show_tasks", "Задачи открытых окон", "Список окон на панели"),
            ("show_indicators", "Индикаторы сети и звука", "Сеть, громкость, батарея"),
            ("show_clock", "Часы и дата", "Открывают календарь"),
        )
        for key, label, hint in items:
            row = (x0, y, x1, y + 52)
            canvas.rounded(row, 12, theme.color("surface_raised"))
            canvas.text((x0 + 14, y + 12), label, size, theme.color("text"))
            canvas.text((x0 + 14, y + 30), hint, theme.metric("font_small"),
                        theme.color("text_faint"))
            toggle_box = (x1 - 120, y + 12, x1 - 20, y + 40)
            widgets.toggle(canvas, toggle_box, theme, ctx.settings.get("panel", key))
            ctx.hit(row, "setting.toggle", f"panel.{key}", hits=layer)
            y += 60

        widgets.section_label(canvas, (x0, y), theme, "Формат часов")
        y += 26
        for key, label in (("clock_24h", "24-часовой формат"), ("show_seconds", "Показывать секунды")):
            row = (x0, y, x1, y + 42)
            canvas.rounded(row, 12, theme.color("surface_raised"))
            canvas.text((x0 + 14, (y + y + 42) / 2), label, size,
                        theme.color("text"), anchor="lm")
            toggle_box = (x1 - 120, y + 7, x1 - 20, y + 35)
            widgets.toggle(canvas, toggle_box, theme, ctx.settings.get("panel", key))
            ctx.hit(row, "setting.toggle", f"panel.{key}", hits=layer)
            y += 50

    # --- Поведение -------------------------------------------------------
    def _render_behavior(self, canvas, layer, x0, top, x1, bottom):
        ctx = self.ctx
        theme = ctx.theme
        size = theme.metric("font_ui")
        y = top

        widgets.section_label(canvas, (x0, y), theme, "Рабочие столы")
        y += 26
        count = int(ctx.settings.get("behavior", "workspace_count"))
        row = (x0, y, x1, y + 58)
        canvas.rounded(row, 12, theme.color("surface_raised"))
        canvas.text((x0 + 14, y + 10), "Количество столов", size, theme.color("text"))
        canvas.text((x0 + 14, y + 30), "Показывается индикаторами в центре панели",
                    theme.metric("font_small"), theme.color("text_faint"))
        for index, value in enumerate((2, 3, 4, 5, 6)):
            box = (x1 - 40 - (4 - index) * 40, y + 12, x1 - (4 - index) * 40, y + 46)
            active = count == value
            color = theme.color("accent") if active else theme.with_alpha("text", 22)
            canvas.rounded(box, 9, color)
            canvas.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), str(value),
                        size, theme.on_accent() if active else theme.color("text_dim"),
                        bold=active, anchor="mm")
            ctx.hit(box, "setting.set", ("behavior", "workspace_count", value), hits=layer)
        y += 68

        widgets.section_label(canvas, (x0, y), theme, "Интерфейс")
        y += 26
        for key, label, hint in (
            ("show_window_titles", "Названия окон на панели", "Иначе только иконки"),
            ("super_opens_menu", "Super открывает меню", "Клавиша Super — меню приложений"),
        ):
            row = (x0, y, x1, y + 52)
            canvas.rounded(row, 12, theme.color("surface_raised"))
            canvas.text((x0 + 14, y + 12), label, size, theme.color("text"))
            canvas.text((x0 + 14, y + 30), hint, theme.metric("font_small"),
                        theme.color("text_faint"))
            toggle_box = (x1 - 120, y + 12, x1 - 20, y + 40)
            widgets.toggle(canvas, toggle_box, theme, ctx.settings.get("behavior", key))
            ctx.hit(row, "setting.toggle", f"behavior.{key}", hits=layer)
            y += 60

        # Сочетания клавиш — только те, что действительно обрабатываются.
        widgets.section_label(canvas, (x0, y), theme, "Клавиатура")
        y += 24
        shortcuts = (
            ("Super", "Меню приложений"),
            ("Alt+Tab / Alt+Shift+Tab", "Переключение окон"),
            ("Esc", "Закрыть панель"),
            ("Стрелки + Enter", "Выбор в меню"),
            ("Super+1…9", "Рабочий стол (Sway)"),
            ("Super+Enter", "Терминал (Sway)"),
        )
        for index, (keys, meaning) in enumerate(shortcuts):
            row_y = y + index * 26
            canvas.rounded((x0, row_y, x0 + 172, row_y + 22), 7,
                           theme.with_alpha("text", 16))
            canvas.text((x0 + 10, row_y + 11), keys, theme.metric("font_small") - 1,
                        theme.color("text"), anchor="lm")
            canvas.text((x0 + 186, row_y + 11), meaning, theme.metric("font_small"),
                        theme.color("text_dim"), anchor="lm")

    # --- Система ---------------------------------------------------------
    def _render_system(self, canvas, layer, x0, top, x1, bottom):
        ctx = self.ctx
        theme = ctx.theme
        size = theme.metric("font_small") + 1
        y = top
        memory = sysinfo.memory()
        os_release = sysinfo.os_release()
        sway_version = "—"
        if ctx.state.compositor_connected:
            try:
                version = ctx.actions.sway.get_version()
            except Exception:  # noqa: BLE001 - композитор мог отключиться
                version = {}
            sway_version = version.get("human_readable", "подключён") \
                if isinstance(version, dict) and version else "подключён"

        rows = (
            ("Система", os_release.get("PRETTY_NAME", "C_OS Linux")),
            ("Ядро", sysinfo.kernel()),
            ("Композитор", f"Sway {sway_version}".strip()),
            ("Оболочка", "LDE 1.0 (Python)"),
            ("Память", f"{memory.get('used_mb', 0)} / {memory.get('total_mb', 0)} МБ"
                       f" ({memory.get('percent', 0)}%)" if memory else "—"),
            ("Время работы", sysinfo.uptime()),
        )
        for label, value in rows:
            row = (x0, y, x1, y + 38)
            canvas.rounded(row, 10, theme.color("surface_raised"))
            canvas.text((x0 + 14, (row[1] + row[3]) / 2), label, size,
                        theme.color("text_dim"), anchor="lm")
            canvas.ellipsized((x1 - 14, (row[1] + row[3]) / 2), value, size,
                              theme.color("text"), (x1 - x0) // 2, anchor="rm")
            y += 44

        if memory:
            widgets.section_label(canvas, (x0, y + 4), theme, "Использование памяти")
            y += 26
            bar = (x0, y, x1, y + 10)
            ratio = memory.get("percent", 0) / 100
            canvas.rounded(bar, 5, theme.with_alpha("text", 26))
            if ratio > 0:
                canvas.accent_gradient((bar[0], bar[1], bar[0] + (bar[2] - bar[0]) * ratio,
                                        bar[3]), 5, theme)
            y += 24

        widgets.section_label(canvas, (x0, y), theme, "Питание")
        y += 26
        supported = {a: (s, h) for a, _l, _i, s, h in ctx.actions.power_actions()}
        for index, (action, label, icon) in enumerate((
                ("logout", "Выйти", "logout"),
                ("reboot", "Перезагрузить", "reboot"),
                ("shutdown", "Выключить", "shutdown"))):
            supported_flag, hint = supported.get(action, (False, "недоступно"))
            box = (x0 + index * 136, y, x0 + index * 136 + 126, y + 44)
            canvas.rounded(box, 11, theme.color("surface_raised"))
            color = theme.color("text") if supported_flag else theme.color("text_faint")
            canvas.icon(icon, box[0] + 12, (box[1] + box[3]) / 2 - 9, 18, color, 1.8)
            canvas.text((box[0] + 38, (box[1] + box[3]) / 2), label, size, color, anchor="lm")
            if supported_flag:
                ctx.hit(box, "power", action, hits=layer)
            else:
                ctx.hit(box, "power.unsupported", (action, label), hits=layer)
                canvas.text((box[0] + 12, box[3] + 10), hint or "недоступно",
                            theme.metric("font_small") - 1, theme.color("text_faint"))
        y += 68
        canvas.text((x0, y), "Настройки хранятся локально; интернет не требуется.",
                    theme.metric("font_small"), theme.color("text_faint"))


def _accent_list():
    return [(name, name) for name in ACCENTS]


def _hover(ctx, action, data) -> bool:
    hover = ctx.state.hover
    return hover is not None and hover == f"{action}:{data}"


class _OffsetHits:
    """Собирает зоны содержимого и добавляет их с экранным смещением."""

    def __init__(self, layer, dx, dy):
        self.layer = layer
        self.dx = dx
        self.dy = dy
        self.pending = []

    @property
    def hits(self):
        return self.pending

    def add(self, box, action, data=None, cursor="pointer"):
        from lde.render.widgets import Hit

        hit = Hit((box[0] + self.dx, box[1] + self.dy,
                   box[2] + self.dx, box[3] + self.dy), action, data, cursor)
        self.pending.append(hit)
        return hit
