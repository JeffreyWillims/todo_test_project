from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram_dialog import Dialog, Window, DialogManager
from aiogram_dialog.widgets.kbd import Button, ScrollingGroup, Select, Cancel, Start, SwitchTo
from aiogram_dialog.widgets.text import Const, Format, List
from aiogram_dialog.widgets.input import MessageInput

from states import TaskSG
from services.api_client import APIClient
import datetime

dialog_router = Router()
api = APIClient()

# --- Геттеры данных (загрузка из API) ---
async def get_tasks(dialog_manager: DialogManager, **kwargs):
    user_id = dialog_manager.event.from_user.id
    tasks = await api.get_tasks(user_id)
    return {"tasks": tasks}

async def get_categories(dialog_manager: DialogManager, **kwargs):
    user_id = dialog_manager.event.from_user.id
    cats = await api.get_categories(user_id)
    return {"categories": cats}

# --- Обработчики действий ---
async def on_task_title_input(message, widget, manager: DialogManager, text: str):
    manager.dialog_data["title"] = text
    # Сразу сохраняем (упрощенно) или идем к выбору категории
    user_id = message.from_user.id
    await api.create_task(user_id, text)
    await message.answer("✅ Задача создана!")
    await manager.switch_to(TaskSG.list)

# --- Окна диалога ---
# 1. Окно списка задач
task_list_window = Window(
    Const("📋 <b>Ваши задачи:</b>"),
    List(
        Format("▫️ {item[title]} (создано: {item[created_at]})"),
        items="tasks"
    ),
    Button(Const("➕ Добавить задачу"), id="add", on_click=lambda c, b, m: m.switch_to(TaskSG.create_title)),
    state=TaskSG.list,
    getter=get_tasks,
)

# 2. Окно ввода названия
create_window = Window(
    Const("✍️ Введите название задачи:"),
    MessageInput(on_task_title_input),
    SwitchTo(Const("🔙 Назад"), id="back", state=TaskSG.list),
    state=TaskSG.create_title
)

# Собираем диалог
dialog_router = Dialog(
    task_list_window,
    create_window,
)