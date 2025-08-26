from aiogram.fsm.state import State, StatesGroup

class UserStates(StatesGroup):
    passport = State()
    contract_selection = State()
    viewing_details = State()
    city_selection = State()
    building_selection = State()
    padez_selection = State()
    home_selection = State()
