from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

home = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="📋 Mening shartnomalarim", callback_data="contract_info")],
        [InlineKeyboardButton(text="🏢 Binolar haqida ma'lumot olish", callback_data="building_info")]
    ]
)

back = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back")]
    ]
)

def contract_details_keyboard(contract_id):
    """Create keyboard for contract details"""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🖼 Xonadon rasmlarini ko'rish", callback_data=f"view_images_{contract_id}")],
            [InlineKeyboardButton(text="📊 Batafsil ma'lumot (PDF)", callback_data=f"detailed_info_{contract_id}")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back_to_contracts")]
        ]
    )

def back_to_contract_keyboard(contract_id):
    """Create back to contract keyboard"""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Shartnomaga qaytish", callback_data=f"contract_{contract_id}")]
        ]
    )
