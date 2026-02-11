from aiogram.fsm.state import State, StatesGroup


class TaskSG(StatesGroup):
    list = State()  # Список задач
    create_title = State()  # Ввод названия
    create_category = State()  # Выбор категории (НОВОЕ)
    link_input = State()  # Ввод токена
