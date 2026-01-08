from aiogram.fsm.state import State, StatesGroup

class TaskSG(StatesGroup):
    list = State()       # Просмотр списка
    create_title = State() # Ввод заголовка
    create_category = State() # Выбор категории (опционально)
    confirm = State()    # Подтверждение