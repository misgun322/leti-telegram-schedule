import asyncio
import os
from datetime import datetime, timedelta, timezone

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramUnauthorizedError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove
from aiogram.utils.token import TokenValidationError

from api import LetiApi
from schedule import DAYS, DAY_NAMES, HELP, ScheduleBot


MOSCOW = timezone(timedelta(hours=3))
NEAR = "Ближайшая пара"
TOMORROW = "Завтра"
BY_DAY = "Выбрать день"
ALL = "Вся неделя"
CHANGE_GROUP = "Сменить группу"
HELP_BUTTON = "Помощь"
MENU = "В меню"
DAY_COMMANDS = dict(zip(DAY_NAMES, DAYS))
WEEK_BUTTONS = {"Нечётная": "1", "Чётная": "2"}
ACTIONS = {NEAR: "near_lesson", TOMORROW: "tomorrow", ALL: "all"}

router = Router()


class Choice(StatesGroup):
    group = State()
    day = State()
    week = State()


def keyboard(*rows):
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=label) for label in row] for row in rows],
        resize_keyboard=True,
    )


main_keyboard = keyboard((NEAR, TOMORROW), (BY_DAY, ALL), (CHANGE_GROUP, HELP_BUTTON))
day_keyboard = keyboard(
    tuple(DAY_NAMES[:3]), tuple(DAY_NAMES[3:6]), (DAY_NAMES[6],), (MENU,)
)
week_keyboard = keyboard(tuple(WEEK_BUTTONS), (MENU,))


async def ask_group(message: Message, state: FSMContext):
    await state.set_state(Choice.group)
    group = (await state.get_data()).get("group")
    markup = keyboard((MENU,)) if group else ReplyKeyboardRemove()
    await message.answer("Введите номер группы, например 1101.", reply_markup=markup)


@router.message(Command("start"))
@router.message(F.text == MENU)
async def show_menu(message: Message, state: FSMContext):
    group = (await state.get_data()).get("group")
    if group is None:
        await ask_group(message, state)
        return

    await state.set_data({"group": group})
    await state.set_state(None)
    await message.answer(f"Группа {group}. Что показать?", reply_markup=main_keyboard)


@router.message(Command("help"))
@router.message(F.text == HELP_BUTTON)
async def show_help(message: Message, state: FSMContext):
    await message.answer(HELP)
    await show_menu(message, state)


@router.message(F.text == CHANGE_GROUP)
async def change_group(message: Message, state: FSMContext):
    await ask_group(message, state)


@router.message(Command("near_lesson", "tomorrow", "all", *DAYS))
async def legacy_command(message: Message, schedule_bot: ScheduleBot):
    answer = await asyncio.to_thread(schedule_bot.answer, message.text, datetime.now(MOSCOW))
    await send_answer(message, answer)


@router.message(Choice.group)
async def save_group(message: Message, state: FSMContext):
    group = (message.text or "").strip()
    if not group.isdecimal():
        await message.answer("Нужен номер группы цифрами, например 1101.")
        return

    await state.update_data(group=group)
    await show_menu(message, state)


async def ask_week(message: Message, state: FSMContext, action: str):
    await state.update_data(action=action)
    await state.set_state(Choice.week)
    await message.answer("Выберите чётность недели.", reply_markup=week_keyboard)


@router.message(F.text.in_([*ACTIONS, BY_DAY]))
async def select_action(message: Message, state: FSMContext, schedule_bot: ScheduleBot):
    group = (await state.get_data()).get("group")
    if group is None:
        await ask_group(message, state)
        return

    if message.text == BY_DAY:
        await state.set_state(Choice.day)
        await message.answer("Выберите день.", reply_markup=day_keyboard)
    elif message.text == ALL:
        await ask_week(message, state, "all")
    else:
        await send_schedule(message, state, schedule_bot, ACTIONS[message.text], group)


@router.message(Choice.day, F.text.in_(DAY_COMMANDS))
async def select_day(message: Message, state: FSMContext):
    await ask_week(message, state, DAY_COMMANDS[message.text])


@router.message(Choice.week, F.text.in_(WEEK_BUTTONS))
async def select_week(message: Message, state: FSMContext, schedule_bot: ScheduleBot):
    data = await state.get_data()
    await send_schedule(
        message, state, schedule_bot, data["action"], data["group"], WEEK_BUTTONS[message.text]
    )


async def send_schedule(message, state, schedule_bot, action, group, week=None):
    await state.set_data({"group": group})
    await state.set_state(None)
    answer = await asyncio.to_thread(
        schedule_bot.get_schedule, action, group, datetime.now(MOSCOW), week
    )
    await send_answer(message, answer)


async def send_answer(message: Message, text: str):
    while len(text) > 4000:
        end = text.rfind("\n", 0, 4000)
        if end <= 0:
            end = 4000
        await message.answer(text[:end])
        text = text[end:].lstrip("\n")
    if text:
        await message.answer(text, reply_markup=main_keyboard)


@router.message()
async def unknown_message(message: Message, state: FSMContext):
    current = await state.get_state()
    if current == Choice.day.state:
        await message.answer("Выберите день кнопкой.", reply_markup=day_keyboard)
    elif current == Choice.week.state:
        await message.answer("Выберите чётность кнопкой.", reply_markup=week_keyboard)
    else:
        await show_menu(message, state)


async def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Задайте переменную окружения TELEGRAM_BOT_TOKEN.")
        return

    dispatcher = Dispatcher(events_isolation=SimpleEventIsolation())
    dispatcher.include_router(router)
    try:
        async with Bot(token) as bot:
            await bot.get_me()
            print("Бот запущен. Для остановки нажмите Ctrl+C.")
            await dispatcher.start_polling(
                bot, schedule_bot=ScheduleBot(LetiApi()), close_bot_session=False
            )
    except (TokenValidationError, TelegramUnauthorizedError):
        print("Telegram не принял токен. Проверьте TELEGRAM_BOT_TOKEN.")


if __name__ == "__main__":
    asyncio.run(main())
