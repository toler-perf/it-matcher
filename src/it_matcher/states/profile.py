from aiogram.fsm.state import State, StatesGroup


class ProfileStates(StatesGroup):
    name = State()
    photo = State()
    bio = State()
    role = State()
    looking_for_role = State()
    project_name = State()
    project_description = State()
    project_link = State()
