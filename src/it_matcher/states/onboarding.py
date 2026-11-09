from aiogram.fsm.state import State, StatesGroup


class OnboardingStates(StatesGroup):
    language = State()
    name = State()
    photo = State()
    bio = State()
    role = State()
    has_project = State()
    project_name = State()
    project_description = State()
    project_link = State()
    looking_for_role = State()
