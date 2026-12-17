from datetime import timedelta
from http.client import HTTPException


DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY_NAMES = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
WEEK_NAMES = {"1": "нечётная", "2": "чётная"}
HELP = """Расписание ЛЭТИ

«Ближайшая пара» — следующее занятие.
«Завтра» — расписание на завтра. Если завтра воскресенье, покажу понедельник.
«Выбрать день» — расписание на выбранный день и чётность недели.
«Вся неделя» — расписание на все дни выбранной недели.
«Сменить группу» — ввести другой номер группы."""


def week_for(day, first_day):
    monday = first_day - timedelta(days=first_day.weekday())
    weeks = (day - monday).days // 7
    return str(weeks % 2 + 1)


def lessons_for(days, weekday, week):
    lessons = []
    for lesson in days.get(str(weekday), {}).get("lessons", []):
        if lesson["week"] in (week, "3"):
            lessons.append(lesson)
    return sorted(lessons, key=lambda lesson: lesson["start_time"])


def show_lesson(lesson):
    text = f'{lesson["start_time"]}–{lesson["end_time"]} {lesson["name"]}'
    details = []
    for field in ("subjectType", "room", "teacher", "second_teacher", "comment"):
        value = (lesson.get(field) or "").strip()
        if value:
            details.append(value)
    if details:
        text += "\n" + ", ".join(details)
    return text


def show_day(days, weekday, week):
    lines = [DAY_NAMES[weekday]]
    for lesson in lessons_for(days, weekday, week):
        lines.append(show_lesson(lesson))
    if len(lines) == 1:
        lines.append("Занятий нет.")
    return "\n".join(lines)


class ScheduleBot:
    def __init__(self, api):
        self.api = api

    def answer(self, text, now):
        parts = text.split()
        if not parts:
            return HELP
        command = parts[0].lstrip("/").split("@", 1)[0].lower()
        if command in ("start", "help"):
            return HELP
        if command in ("tomorrow", "near_lesson"):
            if len(parts) != 2:
                return f"Пример: /{command} 1101"
        elif command in DAYS or command == "all":
            if len(parts) != 3 or parts[1] not in WEEK_NAMES:
                return f"Пример: /{command} 1 1101. Неделя: 1 или 2."
        else:
            return HELP

        week = parts[1] if len(parts) == 3 else None
        return self.get_schedule(command, parts[-1], now, week)

    def get_schedule(self, command, group, now, week=None):
        try:
            days = self.api.schedule(group)
            if days is None:
                return f"Группа {group} не найдена в опубликованном расписании."
            if command in ("tomorrow", "near_lesson"):
                first, last = self.api.semester()
                if command == "tomorrow":
                    return self.tomorrow(days, group, now, first, last)
                return self.near_lesson(days, group, now, first, last)
            header = f"Группа {group}, {WEEK_NAMES[week]} неделя"
            weekdays = range(7) if command == "all" else [DAYS.index(command)]
            sections = [header]
            for day in weekdays:
                sections.append(show_day(days, day, week))
            return "\n\n".join(sections)
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
            return "Не удалось получить или прочитать расписание ЛЭТИ. Попробуйте позже."

    def tomorrow(self, days, group, now, first, last):
        day = now.date() + timedelta(days=1)
        if day.weekday() == 6:
            day += timedelta(days=1)
        if not first <= day <= last:
            return "Эта дата вне опубликованного семестра."
        week = week_for(day, first)
        header = f"Группа {group}, {day:%d.%m.%Y}, {WEEK_NAMES[week]} неделя"
        return header + "\n\n" + show_day(days, day.weekday(), week)

    def near_lesson(self, days, group, now, first, last):
        today = now.date()
        seconds = now.hour * 3600 + now.minute * 60 + now.second
        for shift in range(15):
            day = today + timedelta(days=shift)
            if day < first:
                continue
            if day > last:
                break
            for lesson in lessons_for(days, day.weekday(), week_for(day, first)):
                if day > today or lesson["start_time_seconds"] >= seconds:
                    return f"Группа {group}, {day:%d.%m.%Y}\n" + show_lesson(lesson)
        return "В расписании на ближайшие две недели занятий нет."
