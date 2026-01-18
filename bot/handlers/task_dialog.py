from aiogram import Router
from aiogram.types import Message
from aiogram_dialog import Dialog, DialogManager, Window
from aiogram_dialog.widgets.input import MessageInput
from aiogram_dialog.widgets.kbd import Button, SwitchTo
from aiogram_dialog.widgets.text import Const, Format, List

from bot.clients import APIClient
from bot.states import TaskSG

dialog_router = Router()


# --- Геттеры (Загрузка данных) ---
async def get_tasks(dialog_manager: DialogManager, **kwargs):
    api: APIClient = dialog_manager.middleware_data["api_client"]
    user = dialog_manager.event.from_user

    data = {
        "username": user.first_name or user.username or "User",
        "tasks": [],
        "count": 0,
        "error": None,
    }

    try:
        tasks = await api.get_tasks(user.id)
        data.update({"tasks": tasks, "count": len(tasks)})
    except Exception as e:
        # Логируем ошибку, но не крашим бота
        print(f"API Error: {e}")
        data["error"] = "Сервис временно недоступен"

    return data


# --- Обработчики действий ---
async def on_task_title_input(message: Message, widget, manager: DialogManager):
    """Хендлер ввода названия задачи"""
    api: APIClient = manager.middleware_data["api_client"]
    text = message.text
    user_id = message.from_user.id

    try:
        await api.create_task(user_id, title=text)
        await message.answer(f"✅ Задача <b>{text}</b> создана!")
        # Возвращаемся к списку
        await manager.switch_to(TaskSG.list)
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
        # Можно остаться на том же окне или перейти назад


# --- Окна диалога ---

# 1. Окно списка задач
task_list_window = Window(
    Format("👋 Привет, {username}!\n"),
    Const("📋 <b>Ваши задачи:</b>"),
    # List widget перебирает объекты Pydantic.
    # Обращаемся к полям через точку: item.title
    List(
        Format("▫️ <b>{item.title}</b>\n   <i>Статус: {item.status}</i>"), items="tasks"
    ),
    Button(
        Const("➕ Новая задача"),
        id="add",
        on_click=lambda c, b, m: m.switch_to(TaskSG.create_title),
    ),
    state=TaskSG.list,
    getter=get_tasks,
)

# 2. Окно создания
create_window = Window(
    Const("✍️ <b>Введите название задачи:</b>"),
    Const("<i>(Просто напишите текст сообщения)</i>"),
    MessageInput(on_task_title_input),
    SwitchTo(Const("🔙 Отмена"), id="back", state=TaskSG.list),
    state=TaskSG.create_title,
)

# Собираем диалог
dialog_router = Dialog(
    task_list_window,
    create_window,
)
