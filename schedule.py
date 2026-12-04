from http.client import HTTPException


DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY_NAMES = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
WEEK_NAMES = {"1": "нечётная", "2": "чётная"}
HELP = """Расписание ЛЭТИ

/monday 1 1101 — понедельник нечётной недели
/all 2 1101 — вся чётная неделя

Вместо monday можно написать другой день по-английски.
1 — нечётная неделя, 2 — чётная. 1101 — пример номера группы."""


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

    def answer(self, text):
        parts = text.split()
        if not parts:
            return HELP
        command = parts[0].lstrip("/").split("@", 1)[0].lower()
        if command in ("start", "help"):
            return HELP
        if command in DAYS or command == "all":
            if len(parts) != 3 or parts[1] not in WEEK_NAMES:
                return f"Пример: /{command} 1 1101. Неделя: 1 или 2."
        else:
            return HELP

        group = parts[-1]
        try:
            days = self.api.schedule(group)
            if days is None:
                return f"Группа {group} не найдена в опубликованном расписании."
            week = parts[1]
            header = f"Группа {group}, {WEEK_NAMES[week]} неделя"
            weekdays = range(7) if command == "all" else [DAYS.index(command)]
            sections = [header]
            for day in weekdays:
                sections.append(show_day(days, day, week))
            return "\n\n".join(sections)
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
            return "Не удалось получить или прочитать расписание ЛЭТИ. Попробуйте позже."
