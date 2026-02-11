import logging
from typing import Any

from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram_dialog import Dialog, DialogManager, Window
from aiogram_dialog.widgets.input import MessageInput
from aiogram_dialog.widgets.kbd import Button, Group, Select, SwitchTo
from aiogram_dialog.widgets.text import Const, Format, List

from bot.clients import APIClient
from bot.states import TaskSG

logger = logging.getLogger(__name__)


# --- Геттеры ---
async def get_tasks(dialog_manager: DialogManager, **kwargs):
    api: APIClient = dialog_manager.middleware_data["api_client"]
    user = dialog_manager.event.from_user
    data = {"username": user.first_name, "tasks": [], "count": 0}
    try:
        tasks = await api.get_tasks(user.id)
        data.update({"tasks": tasks, "count": len(tasks)})
    except Exception as e:
        logger.error(f"Tasks error: {e}")
        data["error"] = "Ошибка сети"
    return data


async def get_categories(dialog_manager: DialogManager, **kwargs):
    api: APIClient = dialog_manager.middleware_data["api_client"]
    try:
        categories = await api.get_categories(dialog_manager.event.from_user.id)
        return {"categories": categories}
    except Exception:
        return {"categories": []}


# --- Хендлеры ---


async def on_task_title(message: Message, widget, manager: DialogManager):
    manager.dialog_data["title"] = message.text
    await manager.switch_to(TaskSG.create_category)


async def on_cat_selected(
    callback: CallbackQuery, widget: Any, manager: DialogManager, item_id: str
):
    api: APIClient = manager.middleware_data["api_client"]
    title = manager.dialog_data.get("title")
    cat_id = item_id if item_id != "no_cat" else None

    try:
        await api.create_task(callback.from_user.id, title, cat_id)
        await callback.message.answer(f"✅ Задача <b>{title}</b> создана!")
        await manager.switch_to(TaskSG.list)
    except Exception as e:
        await callback.message.answer("❌ Ошибка создания")
        logger.error(f"Create error: {e}")


async def on_link_input(message: Message, widget, manager: DialogManager):
    api: APIClient = manager.middleware_data["api_client"]
    token = message.text.strip()
    await message.answer("🔄 Проверяю...")
    if await api.link_account(message.from_user.id, token):
        await message.answer("✅ Аккаунт связан (Legacy)!")
        await manager.switch_to(TaskSG.list)
    else:
        await message.answer("❌ Неверный код")


# 👇 НОВЫЙ ХЕНДЛЕР: Обработка нажатия на кнопку "Войти через OAuth"
async def on_oauth_click(callback: CallbackQuery, widget: Any, manager: DialogManager):
    api: APIClient = manager.middleware_data["api_client"]
    try:
        # Генерируем ссылку
        auth_url = await api.get_login_url(callback.from_user.id)

        # Отправляем сообщение с Inline-кнопкой (URL)
        await callback.message.answer(
            "🔐 <b>Авторизация</b>\n\n"
            "Нажмите кнопку ниже для безопасного входа через сайт:",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="🌍 Войти через Сайт", url=auth_url)]
                ]
            ),
        )
    except Exception as e:
        logger.error(f"OAuth Error: {e}")
        await callback.message.answer("❌ Ошибка генерации ссылки входа.")


# --- Окна ---

task_list_window = Window(
    Format("👋 Привет, {username}!"),
    Const("📋 <b>Ваши задачи:</b>"),
    List(Format("▫️ <b>{item.title}</b>\n   📁 {item.category_name}"), items="tasks"),
    # Группа кнопок
    Group(
        Button(
            Const("➕ Новая задача"),
            id="add",
            on_click=lambda c, b, m: m.switch_to(TaskSG.create_title),
        ),
        # 👇 НОВАЯ КНОПКА OAUTH
        Button(Const("🔐 Войти / Связать"), id="oauth_login", on_click=on_oauth_click),
        # Старая кнопка (оставим как запасной вариант, но сделаем менее заметной)
        SwitchTo(Const("🔑 Ввести код вручную"), id="link", state=TaskSG.link_input),
    ),
    state=TaskSG.list,
    getter=get_tasks,
)

title_window = Window(
    Const("✍️ Введите название задачи:"),
    MessageInput(on_task_title),
    SwitchTo(Const("🔙 Назад"), id="back", state=TaskSG.list),
    state=TaskSG.create_title,
)

category_window = Window(
    Format("📂 Выберите категорию для: <b>{dialog_data[title]}</b>"),
    Group(
        Select(
            Format("{item.name}"),
            id="cat_sel",
            item_id_getter=lambda x: x.id,
            items="categories",
            on_click=on_cat_selected,
        ),
        width=2,
    ),
    Button(
        Const("🚫 Без категории"),
        id="no_cat",
        on_click=lambda c, b, m: on_cat_selected(c, b, m, "no_cat"),
    ),
    state=TaskSG.create_category,
    getter=get_categories,
)

link_window = Window(
    Const("🔗 Введите код с сайта:"),
    MessageInput(on_link_input),
    SwitchTo(Const("🔙 Назад"), id="back_link", state=TaskSG.list),
    state=TaskSG.link_input,
)

dialog_router = Dialog(task_list_window, title_window, category_window, link_window)
