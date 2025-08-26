import os
import django
from aiogram import Router, F, Bot, types
from aiogram.filters import StateFilter, CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, FSInputFile, InputMediaPhoto, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from asgiref.sync import sync_to_async
from datetime import datetime, timedelta
import tempfile
import re
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration
import asyncio

# Django setup
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from main.models import *
from bot.settings.states import UserStates
# To'g'ri import yo'li
from bot.settings.languages import get_text, get_language_keyboard, get_home_keyboard, get_back_keyboard
from django.db.models import IntegerField
from django.db.models.functions import Cast

router = Router()
dp = router

def is_valid_passport(passport):
    """Validate passport format"""
    return bool(re.fullmatch(r'[A-Z]{2}\d{7}', passport))

async def get_user_language(user_id):
    """Get user's language preference"""
    try:
        user = await sync_to_async(BotUser.objects.filter(telegram_id=user_id).first)()
        if user and user.language:
            return user.language
    except:
        pass
    return 'uz_latin'  # Default language

async def set_user_language(user_id, language_code):
    """Set user's language preference"""
    try:
        user = await sync_to_async(BotUser.objects.filter(telegram_id=user_id).first)()
        if user:
            user.language = language_code
            await sync_to_async(user.save)()
        else:
            await sync_to_async(BotUser.objects.create)(
                telegram_id=user_id,
                language=language_code
            )
    except Exception as e:
        print(f"Error setting language: {e}")

# ==================== BASIC COMMANDS ====================

@dp.message(CommandStart())
async def start_command(message: Message, state: FSMContext):
    """Handle /start command"""
    user = await sync_to_async(BotUser.objects.filter(telegram_id=message.from_user.id).first)()
    
    if not user or not user.language:
        # First time user - ask for language
        if not user:
            await sync_to_async(BotUser.objects.create)(
                telegram_id=message.from_user.id,
                first_name=message.from_user.full_name,
            )
        
        await message.answer(
            text=get_text('uz_latin', 'choose_language'),
            reply_markup=get_language_keyboard()
        )
    else:
        # Existing user - show home menu
        lang = user.language
        await message.answer(
            text=get_text(lang, 'welcome'),
            reply_markup=get_home_keyboard(lang)
        )
    
    await state.clear()

@dp.message(Command('lang'))
async def lang_command(message: Message, state: FSMContext):
    """Language selection command"""
    lang = await get_user_language(message.from_user.id)
    await message.answer(
        text=get_text(lang, 'language_settings'),
        reply_markup=get_language_keyboard()
    )

# ==================== LANGUAGE HANDLERS ====================

@dp.callback_query(F.data.startswith("lang_"))
async def language_selection_callback(callback: CallbackQuery, state: FSMContext):
    """Handle language selection"""
    language_code = callback.data.split("_", 1)[1]
    
    # Set user language
    await set_user_language(callback.from_user.id, language_code)
    
    # Show success message and home menu
    await callback.message.edit_text(
        text=get_text(language_code, 'language_changed'),
    )
    
    # Send home menu
    await callback.message.answer(
        text=get_text(language_code, 'welcome'),
        reply_markup=get_home_keyboard(language_code)
    )

@dp.callback_query(F.data == "change_language")
async def change_language_callback(callback: CallbackQuery, state: FSMContext):
    """Show language selection menu"""
    lang = await get_user_language(callback.from_user.id)
    await callback.message.edit_text(
        text=get_text(lang, 'language_settings'),
        reply_markup=get_language_keyboard()
    )

@dp.callback_query(F.data == "back")
async def back_callback(callback: CallbackQuery, state: FSMContext):
    """Handle back button"""
    lang = await get_user_language(callback.from_user.id)
    await callback.message.edit_text(
        text=get_text(lang, 'welcome'),
        reply_markup=get_home_keyboard(lang)
    )
    await state.clear()

# ==================== CONTRACT HANDLERS ====================

@dp.callback_query(F.data == "contract_info")
async def contract_info(callback: CallbackQuery, state: FSMContext):
    """Start contract information flow"""
    lang = await get_user_language(callback.from_user.id)
    await callback.message.edit_text(
        text=f"<b>{get_text(lang, 'enter_passport')}</b>",
        reply_markup=get_back_keyboard(lang)
    )
    await state.set_state(UserStates.passport)

@dp.message(UserStates.passport)
async def passport_contracts(message: Message, state: FSMContext):
    """Handle passport input and show contracts"""
    lang = await get_user_language(message.from_user.id)
    passport = message.text.strip().upper()
    
    if is_valid_passport(passport):
        contracts = await sync_to_async(list)(Client.objects.filter(passport=passport))
        if contracts:
            await state.update_data(passport=passport)
            
            btn = InlineKeyboardBuilder()
            client_name = None
            for contract in contracts:
                client = await sync_to_async(lambda c=contract: c.client)()
                if not client_name and client:
                    client_name = client.full_name
                btn.add(InlineKeyboardButton(
                    text=f"#{contract.contract} - {client.full_name if client else 'N/A'}", 
                    callback_data=f"contract_{contract.pk}"
                ))
            btn.add(InlineKeyboardButton(
                text=get_text(lang, 'back'), 
                callback_data="back"
            ))
            btn.adjust(1)
            
            await message.answer(
                text=f"<b>{get_text(lang, 'client')}: {client_name or 'N/A'}\n\n{get_text(lang, 'contracts_list')}</b>",
                reply_markup=btn.as_markup()
            )
            await state.clear()
        else:
            await message.answer(
                text=f"<b>{get_text(lang, 'contracts_not_found')}</b>",
                reply_markup=get_back_keyboard(lang)
            )
    else:
        await message.answer(
            text=f"<b>{get_text(lang, 'invalid_passport')}</b>",
            reply_markup=get_back_keyboard(lang)
        )

@dp.callback_query(F.data == "back_to_contracts")
async def back_to_contracts_callback(callback: CallbackQuery, state: FSMContext):
    """Go back to contracts list"""
    lang = await get_user_language(callback.from_user.id)
    data = await state.get_data()
    passport = data.get('passport')
    
    if passport:
        contracts = await sync_to_async(list)(Client.objects.filter(passport=passport))
        if contracts:
            btn = InlineKeyboardBuilder()
            client_name = None
            for contract in contracts:
                client = await sync_to_async(lambda c=contract: c.client)()
                if not client_name and client:
                    client_name = client.full_name
                btn.add(InlineKeyboardButton(
                    text=f"#{contract.contract} - {client.full_name if client else 'N/A'}", 
                    callback_data=f"contract_{contract.pk}"
                ))
            btn.add(InlineKeyboardButton(
                text=get_text(lang, 'back'), 
                callback_data="back"
            ))
            btn.adjust(1)
            
            await callback.message.edit_text(
                text=f"<b>{get_text(lang, 'client')}: {client_name or 'N/A'}\n\n{get_text(lang, 'contracts_list')}</b>",
                reply_markup=btn.as_markup()
            )
        else:
            await callback.message.edit_text(
                text=f"<b>{get_text(lang, 'contracts_not_found')}</b>",
                reply_markup=get_back_keyboard(lang)
            )
    else:
        await callback.message.edit_text(
            text=f"<b>{get_text(lang, 'enter_passport')}</b>",
            reply_markup=get_back_keyboard(lang)
        )
        await state.set_state(UserStates.passport)

@dp.callback_query(F.data.startswith("contract_"))
async def contract_callback(callback: CallbackQuery, state: FSMContext):
    """Show contract details"""
    lang = await get_user_language(callback.from_user.id)
    contract_id = callback.data.split("_")[1]
    contract = await sync_to_async(Client.objects.filter(pk=contract_id).first)()
    
    if contract:
        await state.update_data(contract_id=contract_id, passport=contract.passport)
        
        client = await sync_to_async(lambda: contract.client)()
        home = await sync_to_async(lambda: contract.home)()
        
        if home:
            home_info = await sync_to_async(lambda: home.home)()
            building = await sync_to_async(lambda: home.building)()
            city = await sync_to_async(lambda: building.city if building else None)()
        else:
            home_info = None
            building = None
            city = None
        
        rasrochka_entries = await sync_to_async(list)(
            Rasrochka.objects.filter(client=contract).order_by('month')
        )
        
        total_paid = sum(entry.amount_paid for entry in rasrochka_entries)
        total_remaining = sum(entry.qoldiq for entry in rasrochka_entries)
        
        if city and building and home_info:
            location = f"{city.name}, {building.name}, {home_info.padez_number}-{get_text(lang, 'entrance').lower()}, {home_info.home_number}-{get_text(lang, 'apartment_number').lower()}"
        else:
            location = get_text(lang, 'no_info')
        
        total_price = int(contract.home_price) if contract.home_price else 0
        formatted_price = f"{total_price:,}".replace(",", " ")
        formatted_remaining = f"{total_remaining:,}".replace(",", " ")
        
        status_emoji = {
            "Rasmiylashtirilmoqda": "🟡",
            "Rasmiylashtirilgan": "🔵", 
            "Tugallangan": "🟢",
            "Bekor qilingan": "🔴"
        }.get(contract.status, "⚪")
        
        contract_text = f"""<b>{get_text(lang, 'contract_details')}</b>

👤 <b>{get_text(lang, 'client_name')}</b> {client.full_name if client else 'N/A'}
📄 <b>{get_text(lang, 'contract_number')}</b> #{contract.contract}
🏠 <b>{get_text(lang, 'apartment')}</b> {location}
💰 <b>{get_text(lang, 'total_price')}</b> {formatted_price} {get_text(lang, 'som')}
💳 <b>{get_text(lang, 'remaining_debt')}</b> {formatted_remaining} {get_text(lang, 'som')}
{status_emoji} <b>{get_text(lang, 'status')}</b> {contract.status}

📅 <b>{get_text(lang, 'created_date')}</b> {contract.created.strftime('%d.%m.%Y') if contract.created else get_text(lang, 'no_info')}"""

        btn = InlineKeyboardBuilder()
        btn.add(InlineKeyboardButton(
            text=get_text(lang, 'view_images'), 
            callback_data=f"view_images_{contract_id}"
        ))
        btn.add(InlineKeyboardButton(
            text=get_text(lang, 'detailed_info_pdf'), 
            callback_data=f"detailed_info_{contract_id}"
        ))
        btn.add(InlineKeyboardButton(
            text=get_text(lang, 'back'), 
            callback_data="back_to_contracts"
        ))
        btn.adjust(1)
        
        await callback.message.edit_text(
            text=contract_text,
            reply_markup=btn.as_markup()
        )
    else:
        await callback.message.edit_text(
            text=f"<b>{get_text(lang, 'contract_not_found')}</b>",
            reply_markup=get_back_keyboard(lang)
        )

@dp.callback_query(F.data.startswith("view_images_"))
async def view_images_callback(callback: CallbackQuery, state: FSMContext):
    """View contract images"""
    lang = await get_user_language(callback.from_user.id)
    contract_id = callback.data.split("_")[2]
    
    contract = await sync_to_async(Client.objects.filter(pk=contract_id).first)()
    if not contract:
        await callback.answer(get_text(lang, 'contract_not_found'), show_alert=True)
        return
    
    home = await sync_to_async(lambda: contract.home)()
    if not home:
        await callback.answer(get_text(lang, 'no_images'), show_alert=True)
        return
    
    home_info = await sync_to_async(lambda: home.home)()
    if not home_info:
        await callback.answer(get_text(lang, 'no_images'), show_alert=True)
        return
    
    floor_plan = home_info.floor_plan
    floor_plan_drawing = home_info.floor_plan_drawing
    
    images_sent = []
    
    if floor_plan and floor_plan.name:
        try:
            images_sent.append(InputMediaPhoto(
                media=FSInputFile(floor_plan.path),
                caption=f"<b>{get_text(lang, 'apartment_plan')}</b>"
            ))
        except Exception as e:
            print(f"Floor plan error: {e}")
    
    if floor_plan_drawing and floor_plan_drawing.name:
        try:
            images_sent.append(InputMediaPhoto(
                media=FSInputFile(floor_plan_drawing.path),
                caption=f"<b>{get_text(lang, 'apartment_drawing')}</b>"
            ))
        except Exception as e:
            print(f"Floor plan drawing error: {e}")
    
    if images_sent:
        try:
            await callback.message.answer_media_group(media=images_sent)
            await callback.message.answer(
                text=f"<b>{get_text(lang, 'images_shown_above')}</b>",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(
                        text=get_text(lang, 'back'), 
                        callback_data=f"contract_{contract_id}"
                    )
                ]])
            )
        except Exception as e:
            print(f"Media group error: {e}")
            await callback.answer(get_text(lang, 'error_loading_images'), show_alert=True)
    else:
        await callback.answer(get_text(lang, 'no_images'), show_alert=True)

@dp.callback_query(F.data.startswith("detailed_info_"))
async def detailed_info_callback(callback: CallbackQuery, state: FSMContext):
    """Generate and send detailed PDF"""
    lang = await get_user_language(callback.from_user.id)
    contract_id = callback.data.split("_")[2]
    
    await callback.answer(get_text(lang, 'generating_pdf'))
    
    try:
        contract = await sync_to_async(Client.objects.filter(pk=contract_id).first)()
        if not contract:
            await callback.message.answer(get_text(lang, 'contract_not_found'))
            return
        
        client = await sync_to_async(lambda: contract.client)()
        home = await sync_to_async(lambda: contract.home)()
        
        if home:
            home_info = await sync_to_async(lambda: home.home)()
            building = await sync_to_async(lambda: home.building)()
            city = await sync_to_async(lambda: building.city if building else None)()
        else:
            home_info = None
            building = None
            city = None
        
        rasrochka_entries = await sync_to_async(list)(
            Rasrochka.objects.filter(client=contract).order_by('month')
        )
        
        # Generate HTML content with improved design
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>{get_text(lang, 'contract_details')}</title>
            <style>
                body {{ 
                    font-family: 'Arial', sans-serif; 
                    margin: -20px -30px; 
                    line-height: 1.5;
                    color: #333;
                    background-color: #fff;
                }}
                .header {{ 
                    text-align: left; 
                    margin-bottom: 20px; 
                }}
                .header h1 {{
                    color: #4472C4;
                    margin: 0;
                    font-size: 24px;
                    font-weight: bold;
                }}
                .header .subtitle {{
                    color: #666;
                    margin: 5px 0 0 0;
                    font-size: 12px;
                }}
                .divider {{
                    border-bottom: 1px solid #4472C4;
                    margin: 15px 0 25px 0;
                }}
                .section {{ 
                    margin-bottom: 25px; 
                    position: relative;
                    padding-left: 15px;
                    border-left: 3px solid #4472C4;
                }}
                .section-title {{ 
                    color: #4472C4;
                    margin: 0 0 15px 0;
                    font-size: 16px;
                    font-weight: bold;
                }}
                .info-row {{
                    margin: 8px 0;
                }}
                .info-label {{
                    font-weight: 600;
                    color: #555;
                    display: inline-block;
                    width: 120px;
                    margin-right: 20px;
                }}
                .info-value {{
                    color: #333;
                    display: inline-block;
                }}
                .payment-table {{ 
                    width: 100%; 
                    border-collapse: collapse; 
                    margin-top: 10px;
                }}
                .payment-table th {{ 
                    background: #4472C4; 
                    color: white;
                    padding: 8px; 
                    text-align: center;
                    font-weight: 600;
                    font-size: 12px;
                }}
                .payment-table td {{ 
                    padding: 8px; 
                    text-align: center;
                    font-size: 12px;
                    border-bottom: 1px solid #eee;
                }}
                .payment-table tr:nth-child(even) {{
                    background-color: #f9f9f9;
                }}
                .paid-row {{
                    background-color: #e8f5e8 !important;
                }}
                .unpaid-row {{
                    background-color: #ffeaea !important;
                }}
                .contract-badge {{
                    background: #4472C4;
                    color: white;
                    padding: 2px 8px;
                    border-radius: 4px;
                    font-size: 12px;
                    font-weight: 600;
                }}
                .footer {{
                    margin-top: 30px;
                    text-align: center;
                    color: #888;
                    font-size: 10px;
                    border-top: 1px solid #ddd;
                    padding-top: 10px;
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>SHARTNOMA MA'LUMOTLARI</h1>
                <p class="subtitle">Yaratilgan sana: {datetime.now().strftime('%d.%m.%Y %H:%M')}</p>
            </div>
            
            <div class="divider"></div>
            
            <div class="section">
                <h2 class="section-title">Mijoz ma'lumotlari</h2>
                <div class="info-row">
                    <span class="info-label">To'liq ismi:</span>
                    <span class="info-value">{client.full_name if client else 'N/A'}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Telefon:</span>
                    <span class="info-value">{client.phone if client else 'N/A'}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Passport:</span>
                    <span class="info-value">{contract.passport}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Manzil:</span>
                    <span class="info-value">{contract.location if contract.location else 'N/A'}</span>
                </div>
            </div>
            
            <div class="section">
                <h2 class="section-title">Shartnoma ma'lumotlari</h2>
                <div class="info-row">
                    <span class="info-label">Shartnoma №:</span>
                    <span class="info-value"><span class="contract-badge">#{contract.contract}</span></span>
                </div>
                <div class="info-row">
                    <span class="info-label">Holati:</span>
                    <span class="info-value">{contract.status}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Yaratilgan:</span>
                    <span class="info-value">{contract.created.strftime('%d.%m.%Y') if contract.created else get_text(lang, 'no_info')}</span>
                </div>
            </div>
            
            <div class="section">
                <h2 class="section-title">Xonadon ma'lumotlari</h2>
                <div class="info-row">
                    <span class="info-label">Joylashuv:</span>
                    <span class="info-value">{city.name if city else get_text(lang, 'no_info')}, {building.name if building else get_text(lang, 'no_info')}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Xonadon:</span>
                    <span class="info-value">{home_info.padez_number if home_info else get_text(lang, 'no_info')}-padez, {home_info.home_number if home_info else get_text(lang, 'no_info')}-xonadon</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Maydon:</span>
                    <span class="info-value">{home_info.field if home_info else get_text(lang, 'no_info')} m²</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Narx:</span>
                    <span class="info-value"><strong>{f"{int(contract.home_price):,}".replace(",", " ") if contract.home_price else get_text(lang, 'no_info')} {get_text(lang, 'som')}</strong></span>
                </div>
            </div>
            
            <div class="section">
                <h2 class="section-title">To'lov jadvali</h2>
                <table class="payment-table">
                    <thead>
                        <tr>
                            <th>Oy</th>
                            <th>To'lov miqdori</th>
                            <th>To'langan</th>
                            <th>Qoldiq</th>
                            <th>To'lov sanasi</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        total_payment = 0
        total_paid = 0
        total_remaining = 0
        
        for entry in rasrochka_entries:
            total_payment += entry.amount
            total_paid += entry.amount_paid
            total_remaining += entry.qoldiq
            
            # Determine row class based on payment status
            if entry.amount_paid >= entry.amount:
                row_class = "paid-row"
            elif entry.amount_paid == 0:
                row_class = "unpaid-row"
            else:
                row_class = ""
            
            html_content += f"""
                        <tr class="{row_class}">
                            <td>{entry.month}</td>
                            <td>{f"{entry.amount:,}".replace(",", " ")} so'm</td>
                            <td>{f"{entry.amount_paid:,}".replace(",", " ")} so'm</td>
                            <td>{f"{entry.qoldiq:,}".replace(",", " ")} so'm</td>
                            <td>{entry.pay_date.strftime('%d.%m.%Y') if entry.pay_date else "To'lanmagan"}</td>
                        </tr>
            """
        
        html_content += f"""
                        <tr style="background-color: #4472C4; color: white; font-weight: bold;">
                            <td>Jami</td>
                            <td>{f"{total_payment:,}".replace(",", " ")} so'm</td>
                            <td>{f"{total_paid:,}".replace(",", " ")} so'm</td>
                            <td>{f"{total_remaining:,}".replace(",", " ")} so'm</td>
                            <td>-</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </body>
        </html>
        """
        
        # Generate PDF
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp_file:
            font_config = FontConfiguration()
            HTML(string=html_content).write_pdf(tmp_file.name, font_config=font_config)
            
            # Send PDF
            await callback.message.answer_document(
                document=FSInputFile(tmp_file.name, filename=f"contract_{contract.contract}_{get_text(lang, 'details')}.pdf"),
                caption=f"<b>{get_text(lang, 'contract_details')} #{contract.contract}</b>"
            )
            
            # Clean up
            os.unlink(tmp_file.name)
            
    except Exception as e:
        print(f"PDF generation error: {e}")
        await callback.message.answer(get_text(lang, 'pdf_generation_error'))

# ==================== BUILDING HANDLERS ====================

@dp.callback_query(F.data == "building_info")
async def building_info_callback(callback: CallbackQuery, state: FSMContext):
    """Show cities list"""
    lang = await get_user_language(callback.from_user.id)
    cities = await sync_to_async(list)(City.objects.all().order_by('name'))
    
    if cities:
        btn = InlineKeyboardBuilder()
        for city in cities:
            btn.add(InlineKeyboardButton(
                text=f"🏙 {city.name}", 
                callback_data=f"city_{city.pk}"
            ))
        btn.add(InlineKeyboardButton(
            text=get_text(lang, 'back'), 
            callback_data="back"
        ))
        btn.adjust(2, 2, 2, 1)
        
        await callback.message.edit_text(
            text=f"<b>{get_text(lang, 'choose_city')}</b>",
            reply_markup=btn.as_markup()
        )
    else:
        await callback.message.edit_text(
            text=f"<b>{get_text(lang, 'no_cities')}</b>",
            reply_markup=get_back_keyboard(lang)
        )

@dp.callback_query(F.data.startswith("city_"))
async def city_buildings_callback(callback: CallbackQuery, state: FSMContext):
    """Show buildings in selected city"""
    lang = await get_user_language(callback.from_user.id)
    city_id = callback.data.split("_")[1]
    
    await state.update_data(city_id=city_id)
    
    city = await sync_to_async(City.objects.filter(pk=city_id).first)()
    if not city:
        await callback.message.edit_text(
            text=f"<b>{get_text(lang, 'city_not_found')}</b>",
            reply_markup=get_back_keyboard(lang)
        )
        return
    
    buildings = await sync_to_async(list)(Building.objects.filter(city=city).order_by('name'))
    
    if buildings:
        btn = InlineKeyboardBuilder()
        for building in buildings:
            btn.add(InlineKeyboardButton(
                text=f"🏢 {building.name}", 
                callback_data=f"building_{building.pk}"
            ))
        btn.add(InlineKeyboardButton(
            text=get_text(lang, 'back'), 
            callback_data="building_info"
        ))
        btn.adjust(2, 2, 2, 1)
        
        await callback.message.edit_text(
            text=f"<b>🏢 {city.name} {get_text(lang, 'buildings_in_city')}</b>",
            reply_markup=btn.as_markup()
        )
    else:
        await callback.message.edit_text(
            text=f"<b>❌ {city.name} {get_text(lang, 'no_buildings')}</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(
                    text=get_text(lang, 'back'), 
                    callback_data="building_info"
                )
            ]])
        )

@dp.callback_query(F.data.startswith("building_"))
async def building_details_callback(callback: CallbackQuery, state: FSMContext):
    """Show building entrances"""
    lang = await get_user_language(callback.from_user.id)
    
    if callback.data == "building_info":
        return await building_info_callback(callback, state)
    
    building_id = callback.data.split("_")[1]
    await state.update_data(building_id=building_id)
    
    building = await sync_to_async(Building.objects.filter(pk=building_id).first)()
    if not building:
        await callback.message.edit_text(
            text=f"<b>{get_text(lang, 'building_not_found')}</b>",
            reply_markup=get_back_keyboard(lang)
        )
        return
    
    city_name = await sync_to_async(lambda: building.city.name if building.city else get_text(lang, 'unknown'))()
    
    btn = InlineKeyboardBuilder()
    for padez in range(1, building.padez + 1):
        btn.add(InlineKeyboardButton(
            text=f"🚪 {padez}", 
            callback_data=f"padez_{building_id}_{padez}"
        ))
    
    data = await state.get_data()
    city_id = data.get('city_id')
    btn.add(InlineKeyboardButton(
        text=get_text(lang, 'back'), 
        callback_data=f"city_{city_id}" if city_id else "building_info"
    ))
    
    btn.adjust(6, 6, 6, 1)
    
    building_text = f"""<b>🏢 {building.name}, {city_name}</b>

<b>{get_text(lang, 'choose_entrance')}</b>"""

    await callback.message.edit_text(
        text=building_text,
        reply_markup=btn.as_markup()
    )

@dp.callback_query(F.data.startswith("padez_"))
async def padez_homes_callback(callback: CallbackQuery, state: FSMContext):
    """Show apartments in selected entrance"""
    lang = await get_user_language(callback.from_user.id)
    parts = callback.data.split("_")
    building_id = parts[1]
    padez_number = int(parts[2])
    
    await state.update_data(padez_number=padez_number)
    
    building = await sync_to_async(Building.objects.filter(pk=building_id).first)()
    if not building:
        await callback.message.edit_text(
            text=f"<b>{get_text(lang, 'building_not_found')}</b>",
            reply_markup=get_back_keyboard(lang)
        )
        return
    
    city_name = await sync_to_async(lambda: building.city.name if building.city else get_text(lang, 'unknown'))()
    
    homes = await sync_to_async(list)(
        HomeInformation.objects.annotate(
            home_number_int=Cast('home_number', IntegerField())
        ).filter(
            home_instances__building_id=building_id,
            padez_number=padez_number
        ).order_by('home_number_int')
    )
    
    if homes:
        homes_text = f"<b>🏢 {building.name}, {city_name}\n{padez_number}-{get_text(lang, 'entrance').lower()}</b>\n\n<b>{get_text(lang, 'building_info_title')}</b>"
        
        btn = InlineKeyboardBuilder()
        
        for home in homes:
            status_emoji = get_text(lang, 'status_free') if not home.busy else get_text(lang, 'status_busy')
            status_emoji = status_emoji[:2]  # Get only emoji part
            
            btn.add(InlineKeyboardButton(
                text=f"{status_emoji} {home.home_number}", 
                callback_data=f"home_{home.pk}"
            ))
        btn.adjust(5)
        
        btn.row(InlineKeyboardButton(
            text=get_text(lang, 'back'), 
            callback_data=f"building_{building_id}"
        ))
        
        await callback.message.edit_text(
            text=homes_text,
            reply_markup=btn.as_markup()
        )
    else:
        await callback.message.edit_text(
            text=f"<b>❌ {building.name}, {padez_number}-{get_text(lang, 'no_apartments')}</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(
                    text=get_text(lang, 'back'), 
                    callback_data=f"building_{building_id}"
                )
            ]])
        )

@dp.callback_query(F.data.startswith("home_"))
async def home_details_callback(callback: CallbackQuery, state: FSMContext):
    """Show apartment details"""
    lang = await get_user_language(callback.from_user.id)
    home_id = callback.data.split("_")[1]
    
    home_info = await sync_to_async(HomeInformation.objects.filter(pk=home_id).first)()
    if not home_info:
        await callback.answer(get_text(lang, 'apartment_not_found'), show_alert=True)
        return
    
    home_instance = await sync_to_async(Home.objects.filter(home=home_info).first)()
    if not home_instance:
        await callback.answer(get_text(lang, 'apartment_not_found'), show_alert=True)
        return
    
    building = await sync_to_async(lambda: home_instance.building)()
    
    total_price = int(home_info.field * home_info.price)
    formatted_total = f"{total_price:,}".replace(",", " ")
    
    status = get_text(lang, 'status_free') if not home_info.busy else get_text(lang, 'status_busy')
    
    short_text = f"""🏠 {home_info.home_number}-{get_text(lang, 'apartment_number').lower()}
🏢 {building.name}
🚪 {home_info.padez_number}-{get_text(lang, 'entrance').lower()}, {home_info.home_floor}-{get_text(lang, 'floor').lower()}
🏠 {home_info.xona} {get_text(lang, 'rooms').lower()}, {home_info.field} m²
💰 {formatted_total} {get_text(lang, 'som')}
{status}"""

    await callback.answer(short_text, show_alert=True)
    
    home_text = f"""<b>{get_text(lang, 'apartment_details')}</b>

<b>{get_text(lang, 'apartment_number')}</b> {home_info.home_number}
<b>{get_text(lang, 'building')}</b> {building.name}
<b>{get_text(lang, 'entrance')}</b> {home_info.padez_number}
<b>{get_text(lang, 'floor')}</b> {home_info.home_floor}
<b>{get_text(lang, 'rooms')}</b> {home_info.xona} ta
<b>{get_text(lang, 'area')}</b> {home_info.field} m²
<b>{get_text(lang, 'price')}</b> {formatted_total} {get_text(lang, 'som')}
<b>{get_text(lang, 'status')}</b> {status}"""

    btn = InlineKeyboardBuilder()
    
    if home_info.floor_plan or home_info.floor_plan_drawing:
        btn.add(InlineKeyboardButton(
            text=get_text(lang, 'view_apartment_images'), 
            callback_data=f"view_home_images_{home_info.pk}"
        ))
    
    btn.add(InlineKeyboardButton(
        text=get_text(lang, 'close'), 
        callback_data=f"close_home_details"
    ))
    btn.adjust(1)
    
    await state.update_data(current_home_id=home_info.pk, current_home_text=home_text)
    
    await callback.message.answer(
        text=home_text,
        reply_markup=btn.as_markup()
    )

@dp.callback_query(F.data == "close_home_details")
async def close_home_details_callback(callback: CallbackQuery, state: FSMContext):
    """Close apartment details"""
    try:
        await callback.message.delete()
    except:
        pass
    await callback.answer()

@dp.callback_query(F.data.startswith("view_home_images_"))
async def view_home_images_callback(callback: CallbackQuery, state: FSMContext):
    """View apartment images"""
    lang = await get_user_language(callback.from_user.id)
    home_id = callback.data.split("_")[3]
    
    home_info = await sync_to_async(HomeInformation.objects.filter(pk=home_id).first)()
    if not home_info:
        await callback.answer(get_text(lang, 'apartment_not_found'), show_alert=True)
        return
    
    floor_plan = home_info.floor_plan
    floor_plan_drawing = home_info.floor_plan_drawing
    
    image_sent = False
    
    if floor_plan and floor_plan.name:
        try:
            await callback.message.edit_media(
                media=InputMediaPhoto(
                    media=FSInputFile(floor_plan.path),
                    caption=f"🏗 <b>{get_text(lang, 'apartment_plan')}</b>"
                ),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(
                        text=get_text(lang, 'back'), 
                        callback_data=f"back_to_home_details_{home_info.pk}"
                    )
                ]])
            )
            image_sent = True
        except Exception as e:
            print(f"Floor plan error: {e}")
    
    if not image_sent and floor_plan_drawing and floor_plan_drawing.name:
        try:
            await callback.message.edit_media(
                media=InputMediaPhoto(
                    media=FSInputFile(floor_plan_drawing.path),
                    caption=f"📐 <b>{get_text(lang, 'apartment_drawing')}</b>"
                ),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(
                        text=get_text(lang, 'back'), 
                        callback_data=f"back_to_home_details_{home_info.pk}"
                    )
                ]])
            )
            image_sent = True
        except Exception as e:
            print(f"Floor plan drawing error: {e}")
    
    if not image_sent:
        await callback.answer(get_text(lang, 'no_images'), show_alert=True)

@dp.callback_query(F.data.startswith("back_to_home_details_"))
async def back_to_home_details_callback(callback: CallbackQuery, state: FSMContext):
    """Go back to apartment details from image view"""
    lang = await get_user_language(callback.from_user.id)
    home_id = callback.data.split("_")[4]
    
    data = await state.get_data()
    home_text = data.get('current_home_text')
    
    if not home_text:
        home_info = await sync_to_async(HomeInformation.objects.filter(pk=home_id).first)()
        if not home_info:
            await callback.answer(get_text(lang, 'apartment_not_found'), show_alert=True)
            return
        
        home_instance = await sync_to_async(Home.objects.filter(home=home_info).first)()
        building = await sync_to_async(lambda: home_instance.building)()
        
        total_price = int(home_info.field * home_info.price)
        formatted_total = f"{total_price:,}".replace(",", " ")
        status = get_text(lang, 'status_free') if not home_info.busy else get_text(lang, 'status_busy')
        
        home_text = f"""<b>{get_text(lang, 'apartment_details')}</b>

<b>{get_text(lang, 'apartment_number')}</b> {home_info.home_number}
<b>{get_text(lang, 'building')}</b> {building.name}
<b>{get_text(lang, 'entrance')}</b> {home_info.padez_number}
<b>{get_text(lang, 'floor')}</b> {home_info.home_floor}
<b>{get_text(lang, 'rooms')}</b> {home_info.xona} ta
<b>{get_text(lang, 'area')}</b> {home_info.field} m²
<b>{get_text(lang, 'price')}</b> {formatted_total} {get_text(lang, 'som')}
<b>{get_text(lang, 'status')}</b> {status}"""
    
    btn = InlineKeyboardBuilder()
    
    home_info = await sync_to_async(HomeInformation.objects.filter(pk=home_id).first)()
    if home_info and (home_info.floor_plan or home_info.floor_plan_drawing):
        btn.add(InlineKeyboardButton(
            text=get_text(lang, 'view_apartment_images'), 
            callback_data=f"view_home_images_{home_id}"
        ))
    
    btn.add(InlineKeyboardButton(
        text=get_text(lang, 'close'), 
        callback_data=f"close_home_details"
    ))
    btn.adjust(1)
    
    try:
        await callback.message.delete()
    except:
        pass
    
    await callback.message.answer(
        text=home_text,
        reply_markup=btn.as_markup()
    )

# ==================== ERROR HANDLERS ====================

@dp.message()
async def handle_unknown_message(message: Message, state: FSMContext):
    """Handle unknown messages"""
    lang = await get_user_language(message.from_user.id)
    current_state = await state.get_state()
    
    if current_state == UserStates.passport:
        # If user is in passport state, handle it
        await passport_contracts(message, state)
    else:
        # Show help message
        await message.answer(
            text=get_text(lang, 'unknown_command'),
            reply_markup=get_home_keyboard(lang)
        )

@dp.callback_query()
async def handle_unknown_callback(callback: CallbackQuery, state: FSMContext):
    """Handle unknown callbacks"""
    lang = await get_user_language(callback.from_user.id)
    await callback.answer(get_text(lang, 'unknown_action'), show_alert=True)
