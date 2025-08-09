# app/states.py

from aiogram.fsm.state import StatesGroup, State

class AuthStates(StatesGroup):
    waiting_fullname = State()   # ждём ввода ФИО
    waiting_email    = State()   # ждём ввода email
    waiting_code     = State()   # ждём ввода кода из письма

class TicketStates(StatesGroup):
    waiting_software      = State()  # ждём название ПО
    waiting_precondition  = State()  # ждём предусловия
    waiting_steps         = State()  # ждём шаги воспроизведения
    waiting_actual        = State()  # ждём фактический результат
    waiting_expected      = State()  # ждём ожидаемый результат
    waiting_software_choice = State()  # выбор из кнопок или «Другое»
    waiting_software_custom = State()  # ввод своего ПО
    waiting_confirmation = State()
    editing_field = State()
    waiting_edit_choice = State()
    waiting_edit_input = State()
    waiting_edit_value      = State()
class SuggestionStates(StatesGroup):
    waiting_software = State()  # ждём название ПО
    waiting_text     = State()  # ждём текст предложения

class InstructionStates(StatesGroup):
    # сюда можно добавить, если понадобится FSM для инструкций
    pass
class TicketSolutionStates(StatesGroup):
    waiting_solution_text = State()
class SuggestionStates(StatesGroup):
    waiting_software      = State()
    waiting_text          = State()
    waiting_confirmation  = State()
