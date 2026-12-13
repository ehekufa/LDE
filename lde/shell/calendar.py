"""Календарь LDE: месяц, навигация, сегодняшняя дата и часы."""

from __future__ import annotations

import calendar
import datetime

from lde.render import icons
from lde.render.canvas import Canvas

_MONTHS = ("Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль",
           "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь")
_WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


class CalendarPanel:
    KEY = "calendar"

    def __init__(self, ctx):
        self.ctx = ctx

    def rect(self, width, height):
        theme = self.ctx.theme
        w = theme.metric("calendar_width")
        margin = theme.metric("panel_height") + 8
        h = 396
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

        # --- время ---
        now = state.now
        clock = now.strftime("%H:%M")
        canvas.text((x0 + pad, y0 + pad), clock, 34, theme.color("text"), bold=True)
        seconds = now.strftime("%S")
        clock_w = canvas.text_width(clock, 34, True)
        canvas.text((x0 + pad + clock_w + 6, y0 + pad + 14), seconds,
                    theme.metric("font_ui"), theme.color("text_dim"))
        date_text = now.strftime("%d.%m.%Y")
        canvas.text((x1 - pad, y0 + pad + 6), date_text, theme.metric("font_ui"),
                    theme.color("text_dim"), anchor="ra")
        weekday = _weekday_full(now)
        canvas.text((x1 - pad, y0 + pad + 26), weekday, theme.metric("font_small"),
                    theme.color("text_faint"), anchor="ra")

        # --- месяц ---
        top = y0 + pad + 58
        canvas.separator(x0 + pad, top - 10, x1 - pad, theme)
        header_y = top
        title = f"{_MONTHS[state.calendar_month - 1]} {state.calendar_year}"
        canvas.text(((x0 + x1) / 2, header_y + 14), title, theme.metric("font_title"),
                    theme.color("text"), bold=True, anchor="mm")
        prev_box = (x0 + pad, header_y, x0 + pad + 32, header_y + 32)
        next_box = (x1 - pad - 32, header_y, x1 - pad, header_y + 32)
        today_box = (prev_box[2] + 4, header_y + 2, prev_box[2] + 74, header_y + 30)
        for btn_box, action, icon in ((prev_box, "calendar.prev", "chevron-left"),
                                      (next_box, "calendar.next", "chevron-right")):
            if _hover(ctx, action, None):
                canvas.rounded(btn_box, 10, theme.with_alpha("text", 16))
            canvas.icon(icon, btn_box[0] + 8, btn_box[1] + 8, 16,
                        theme.color("text"), 2.0)
            ctx.hit(btn_box, action, None, hits=layer)

        # --- сетка ---
        grid_top = header_y + 44
        col_w = (x1 - pad - (x0 + pad)) / 7
        cell_h = 34
        for index, label in enumerate(_WEEKDAYS):
            cx = x0 + pad + col_w * index + col_w / 2
            canvas.text((cx, grid_top), label, theme.metric("font_small"),
                        theme.color("text_faint"), anchor="mm")

        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
            state.calendar_year, state.calendar_month)
        today = datetime.date.today()
        for week_index, week in enumerate(weeks):
            for day_index, day in enumerate(week):
                if not day:
                    continue
                cx = x0 + pad + col_w * day_index + col_w / 2
                cy = grid_top + 26 + week_index * cell_h
                is_today = (day == today.day
                            and state.calendar_month == today.month
                            and state.calendar_year == today.year)
                weekend = day_index >= 5
                if is_today:
                    canvas.circle(cx, cy, 14, theme.color("accent"))
                    color = theme.on_accent()
                else:
                    color = theme.color("text_dim") if weekend else theme.color("text")
                canvas.text((cx, cy), str(day), theme.metric("font_small") + 1,
                            color, bold=is_today, anchor="mm")

        # --- нижняя строка: «сегодня», номер недели, подсказка ---
        hint_y = y1 - pad - 6
        canvas.separator(x0 + pad, hint_y - 22, x1 - pad, theme)
        today_box = (x0 + pad, hint_y - 14, x0 + pad + 78, hint_y + 10)
        if _hover(ctx, "calendar.today", None):
            canvas.rounded(today_box, 10, theme.with_alpha("text", 16))
        else:
            canvas.rounded(today_box, 10, theme.with_alpha("text", 10))
        canvas.text(((today_box[0] + today_box[2]) / 2, (today_box[1] + today_box[3]) / 2),
                    "сегодня", theme.metric("font_small"), theme.color("text_dim"),
                    anchor="mm")
        ctx.hit(today_box, "calendar.today", None, hits=layer)
        week_number = now.isocalendar()[1]
        canvas.text((x1 - pad, hint_y), f"Неделя {week_number} · Esc — закрыть",
                    theme.metric("font_small"), theme.color("text_faint"), anchor="rm")


def _weekday_full(date: datetime.datetime) -> str:
    return ("понедельник", "вторник", "среда", "четверг", "пятница",
            "суббота", "воскресенье")[date.weekday()]


def _hover(ctx, action, data) -> bool:
    hover = ctx.state.hover
    return hover is not None and hover == f"{action}:{data}"
