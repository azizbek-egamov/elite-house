# Bot uchun to'liq til sozlamalari

LANGUAGES = {
    'uz_latin': {
        'name': '🇺🇿 O\'zbekcha',
        'welcome': '👋 Assalomu alaykum.\n\n<i>Kerakli bo\'limni tanlang</i>.',
        'choose_language': '🌐 <b>Tilni tanlang / Choose language / Выберите язык:</b>',
        'language_changed': '✅ Til muvaffaqiyatli o\'zgartirildi!',
        'language_settings': '🌐 Til sozlamalari',
        
        # Main menu
        'my_contracts': '📋 Mening shartnomalarim',
        'building_info': '🏢 Binolar haqida ma\'lumot olish',
        'change_language': '🌐 Tilni o\'zgartirish',
        'back': '⬅️ Orqaga',
        'close': '❌ Yopish',
        
        # Contract section
        'enter_passport': '📄 Passport raqamingizni kiriting (AA1234567):',
        'contracts_not_found': '🤷🏻 Shartnomalar topilmadi.',
        'invalid_data': '🤷🏻 Keltirilgan ma\'lumotlar bo\'yicha shartnomalar aniqlanmadi.\n\nIltimos qaytadan urinib ko\'ring.',
        'invalid_passport': '🤷🏻 Passport raqami noto\'g\'ri kiritilgan.\n\nIltimos qaytadan urinib ko\'ring.',
        'client': 'Mijoz',
        'contracts_list': 'Shartnomalar ro\'yxati:',
        
        # Contract details
        'contract_details': '📋 SHARTNOMA MA\'LUMOTLARI',
        'client_name': 'Mijoz:',
        'contract_number': 'Shartnoma №:',
        'apartment': 'Xonadon:',
        'total_price': 'Umumiy narxi:',
        'remaining_debt': 'Qolgan qarz:',
        'status': 'Holati:',
        'created_date': 'Yaratilgan:',
        'view_images': '🖼 Xonadon rasmlarini ko\'rish',
        'detailed_info_pdf': '📊 Batafsil ma\'lumot (PDF)',
        'back_to_contracts': '⬅️ Shartnomaga qaytish',
        'no_info': 'Ma\'lumot mavjud emas',
        'som': 'so\'m',
        
        # Building section
        'choose_city': '🏙 Shaharni tanlang:',
        'no_cities': '❌ Shaharlar mavjud emas',
        'city_not_found': '❌ Shahar topilmadi',
        'buildings_in_city': 'shahridagi binolar:',
        'no_buildings': 'shahrida binolar mavjud emas',
        'building_not_found': '❌ Bino topilmadi',
        'choose_entrance': '👇 Padezni tanlang:',
        'building_info_title': 'Bino haqida ma\'lumot:',
        'no_apartments': 'padezda xonadonlar mavjud emas',
        'entrance': 'padez',
        'unknown': 'Noma\'lum',
        
        # Apartment details
        'apartment_details': '🏠 XONADON MA\'LUMOTLARI',
        'apartment_number': 'Xonadon:',
        'building': 'Bino:',
        'entrance': 'Padez:',
        'floor': 'Qavat:',
        'rooms': 'Xonalar:',
        'area': 'Maydon:',
        'price': 'Narx:',
        'status_free': '🟢 Bo\'sh',
        'status_busy': '🔴 Band',
        'apartment_not_found': '❌ Xonadon ma\'lumotlari topilmadi',
        'view_apartment_images': '🖼 Xonadon rasmlarini ko\'rish',
        'apartment_plan': '🏗 Xonadon loyihasi',
        'apartment_drawing': '📐 Xonadon chizmasi',
        'no_images': '📷 Bu xonadon uchun rasmlar mavjud emas',
        
        # PDF and images
        'generating_pdf': '📄 PDF hisobot tayyorlanmoqda...\n\nIltimos kuting...',
        'pdf_generation_error': '❌ PDF yaratishda xatolik yuz berdi',
        'pdf_success': '✅ PDF hisobot muvaffaqiyatli yuborildi',
        'images_shown_above': '📸 Xonadon rasmlari yuqorida ko\'rsatildi',
        'error_loading_images': '❌ Rasmlarni yuklashda xatolik yuz berdi',
        'no_apartment_images': '📷 Bu xonadon uchun rasmlar mavjud emas',
        'no_apartment_info': '📷 Xonadon ma\'lumotlari mavjud emas',
        'contract_not_found': '❌ Shartnoma topilmadi',
        
        # PDF content
        'generated_date': 'Yaratilgan sana',
        'client_information': 'Mijoz ma\'lumotlari',
        'full_name': 'To\'liq ismi',
        'passport': 'Passport',
        'phone': 'Telefon',
        'contract_information': 'Shartnoma ma\'lumotlari',
        'apartment_information': 'Xonadon ma\'lumotlari',
        'city': 'Shahar',
        'payment_schedule': 'To\'lov jadvali',
        'month': 'Oy',
        'payment_amount': 'To\'lov miqdori',
        'paid_amount': 'To\'langan',
        'remaining': 'Qoldiq',
        'payment_date': 'To\'lov sanasi',
        'total': 'Jami',
        'not_paid': 'To\'lanmagan',
        'details': 'tafsilotlar',
        
        # Status messages
        'processing': 'Ishlanmoqda...',
        'error': 'Xatolik yuz berdi',
        'success': 'Muvaffaqiyatli',
        'unknown_command': 'Noma\'lum buyruq. Iltimos, menyudan tanlang.',
        'unknown_action': 'Noma\'lum harakat',
    },
    
    'uz_cyrillic': {
        'name': '🇺🇿 Ўзбекча',
        'welcome': '👋 Ассалому алайкум.\n\n<i>Керакли бўлимни танланг</i>.',
        'choose_language': '🌐 <b>Тилни танланг / Choose language / Выберите язык:</b>',
        'language_changed': '✅ Тил муваффақиятли ўзгартирилди!',
        'language_settings': '🌐 Тил созламалари',
        
        # Main menu
        'my_contracts': '📋 Менинг шартномаларим',
        'building_info': '🏢 Бинолар ҳақида маълумот олиш',
        'change_language': '🌐 Тилни ўзгартириш',
        'back': '⬅️ Орқага',
        'close': '❌ Ёпиш',
        
        # Contract section
        'enter_passport': '📄 Паспорт рақамингизни киритинг (AA1234567):',
        'contracts_not_found': '🤷🏻 Шартномалар топилмади.',
        'invalid_data': '🤷🏻 Келтирилган маълумотлар бўйича шартномалар аниқланмади.\n\nИлтимос қайтадан уриниб кўринг.',
        'invalid_passport': '🤷🏻 Паспорт рақами нотўғри киритилган.\n\nИлтимос қайтадан уриниб кўринг.',
        'client': 'Мижоз',
        'contracts_list': 'Шартномалар рўйхати:',
        
        # Contract details
        'contract_details': '📋 ШАРТНОМА МАЪЛУМОТЛАРИ',
        'client_name': 'Мижоз:',
        'contract_number': 'Шартнома №:',
        'apartment': 'Хонадон:',
        'total_price': 'Умумий нархи:',
        'remaining_debt': 'Қолган қарз:',
        'status': 'Ҳолати:',
        'created_date': 'Яратилган:',
        'view_images': '🖼 Хонадон расмларини кўриш',
        'detailed_info_pdf': '📊 Батафсил маълумот (PDF)',
        'back_to_contracts': '⬅️ Шартномага қайтиш',
        'no_info': 'Маълумот мавжуд эмас',
        'som': 'сўм',
        
        # Building section
        'choose_city': '🏙 Шаҳарни танланг:',
        'no_cities': '❌ Шаҳарлар мавжуд эмас',
        'city_not_found': '❌ Шаҳар топилмади',
        'buildings_in_city': 'шаҳридаги бинолар:',
        'no_buildings': 'шаҳрида бинолар мавжуд эмас',
        'building_not_found': '❌ Бино топилмади',
        'choose_entrance': '👇 Падезни танланг:',
        'building_info_title': 'Бино ҳақида маълумот:',
        'no_apartments': 'падезда хонадонлар мавжуд эмас',
        'entrance': 'падез',
        'unknown': 'Номаълум',
        
        # Apartment details
        'apartment_details': '🏠 ХОНАДОН МАЪЛУМОТЛАРИ',
        'apartment_number': 'Хонадон:',
        'building': 'Бино:',
        'entrance': 'Падез:',
        'floor': 'Қават:',
        'rooms': 'Хоналар:',
        'area': 'Майдон:',
        'price': 'Нарх:',
        'status_free': '🟢 Бўш',
        'status_busy': '🔴 Банд',
        'apartment_not_found': '❌ Хонадон маълумотлари топилмади',
        'view_apartment_images': '🖼 Хонадон расмларини кўриш',
        'apartment_plan': '🏗 Хонадон лойиҳаси',
        'apartment_drawing': '📐 Хонадон чизмаси',
        'no_images': '📷 Бу хонадон учун расмлар мавжуд эмас',
        
        # PDF and images
        'generating_pdf': '📄 PDF ҳисобот тайёрланмоқда...\n\nИлтимос кутинг...',
        'pdf_generation_error': '❌ PDF яратишда хатолик юз берди',
        'pdf_success': '✅ PDF ҳисобот муваффақиятли юборилди',
        'images_shown_above': '📸 Хонадон расмлари юқорида кўрсатилди',
        'error_loading_images': '❌ Расмларни юклашда хатолик юз берди',
        'no_apartment_images': '📷 Бу хонадон учун расмлар мавжуд эмас',
        'no_apartment_info': '📷 Хонадон маълумотлари мавжуд эмас',
        'contract_not_found': '❌ Шартнома топилмади',
        
        # PDF content
        'generated_date': 'Яратилган сана',
        'client_information': 'Мижоз маълумотлари',
        'full_name': 'Тўлиқ исми',
        'passport': 'Паспорт',
        'phone': 'Телефон',
        'contract_information': 'Шартнома маълумотлари',
        'apartment_information': 'Хонадон маълумотлари',
        'city': 'Шаҳар',
        'payment_schedule': 'Тўлов жадвали',
        'month': 'Ой',
        'payment_amount': 'Тўлов миқдори',
        'paid_amount': 'Тўланган',
        'remaining': 'Қолдиқ',
        'payment_date': 'Тўлов санаси',
        'total': 'Жами',
        'not_paid': 'Тўланмаган',
        'details': 'тафсилотлар',
        
        # Status messages
        'processing': 'Ишланмоқда...',
        'error': 'Хатолик юз берди',
        'success': 'Муваффақиятли',
        'unknown_command': 'Номаълум буйруқ. Илтимос, менюдан танланг.',
        'unknown_action': 'Номаълум ҳаракат',
    },
    
    'russian': {
        'name': '🇷🇺 Русский',
        'welcome': '👋 Добро пожаловать.\n\n<i>Выберите нужный раздел</i>.',
        'choose_language': '🌐 <b>Выберите язык / Choose language / Тилни танланг:</b>',
        'language_changed': '✅ Язык успешно изменён!',
        'language_settings': '🌐 Настройки языка',
        
        # Main menu
        'my_contracts': '📋 Мои договоры',
        'building_info': '🏢 Информация о зданиях',
        'change_language': '🌐 Изменить язык',
        'back': '⬅️ Назад',
        'close': '❌ Закрыть',
        
        # Contract section
        'enter_passport': '📄 Введите номер паспорта (AA1234567):',
        'contracts_not_found': '🤷🏻 Договоры не найдены.',
        'invalid_data': '🤷🏻 По указанным данным договоры не найдены.\n\nПожалуйста, попробуйте снова.',
        'invalid_passport': '🤷🏻 Номер паспорта введён неверно.\n\nПожалуйста, попробуйте снова.',
        'client': 'Клиент',
        'contracts_list': 'Список договоров:',
        
        # Contract details
        'contract_details': '📋 ИНФОРМАЦИЯ О ДОГОВОРЕ',
        'client_name': 'Клиент:',
        'contract_number': 'Договор №:',
        'apartment': 'Квартира:',
        'total_price': 'Общая стоимость:',
        'remaining_debt': 'Остаток долга:',
        'status': 'Статус:',
        'created_date': 'Создан:',
        'view_images': '🖼 Посмотреть фото квартиры',
        'detailed_info_pdf': '📊 Подробная информация (PDF)',
        'back_to_contracts': '⬅️ Вернуться к договору',
        'no_info': 'Информация недоступна',
        'som': 'сум',
        
        # Building section
        'choose_city': '🏙 Выберите город:',
        'no_cities': '❌ Города недоступны',
        'city_not_found': '❌ Город не найден',
        'buildings_in_city': 'здания в городе:',
        'no_buildings': 'в городе нет зданий',
        'building_not_found': '❌ Здание не найдено',
        'choose_entrance': '👇 Выберите подъезд:',
        'building_info_title': 'Информация о здании:',
        'no_apartments': 'в подъезде нет квартир',
        'entrance': 'подъезд',
        'unknown': 'Неизвестно',
        
        # Apartment details
        'apartment_details': '🏠 ИНФОРМАЦИЯ О КВАРТИРЕ',
        'apartment_number': 'Квартира:',
        'building': 'Здание:',
        'entrance': 'Подъезд:',
        'floor': 'Этаж:',
        'rooms': 'Комнаты:',
        'area': 'Площадь:',
        'price': 'Цена:',
        'status_free': '🟢 Свободна',
        'status_busy': '🔴 Занята',
        'apartment_not_found': '❌ Информация о квартире не найдена',
        'view_apartment_images': '🖼 Посмотреть фото квартиры',
        'apartment_plan': '🏗 План квартиры',
        'apartment_drawing': '📐 Чертёж квартиры',
        'no_images': '📷 Для этой квартиры нет изображений',
        
        # PDF and images
        'generating_pdf': '📄 Подготовка PDF отчёта...\n\nПожалуйста, подождите...',
        'pdf_generation_error': '❌ Ошибка при создании PDF',
        'pdf_success': '✅ PDF отчёт успешно отправлен',
        'images_shown_above': '📸 Фото квартиры показаны выше',
        'error_loading_images': '❌ Ошибка при загрузке изображений',
        'no_apartment_images': '📷 Для этой квартиры нет изображений',
        'no_apartment_info': '📷 Информация о квартире недоступна',
        'contract_not_found': '❌ Договор не найден',
        
        # PDF content
        'generated_date': 'Дата создания',
        'client_information': 'Информация о клиенте',
        'full_name': 'Полное имя',
        'passport': 'Паспорт',
        'phone': 'Телефон',
        'contract_information': 'Информация о договоре',
        'apartment_information': 'Информация о квартире',
        'city': 'Город',
        'payment_schedule': 'График платежей',
        'month': 'Месяц',
        'payment_amount': 'Сумма платежа',
        'paid_amount': 'Оплачено',
        'remaining': 'Остаток',
        'payment_date': 'Дата платежа',
        'total': 'Итого',
        'not_paid': 'Не оплачено',
        'details': 'подробности',
        
        # Status messages
        'processing': 'Обработка...',
        'error': 'Произошла ошибка',
        'success': 'Успешно',
        'unknown_command': 'Неизвестная команда. Пожалуйста, выберите из меню.',
        'unknown_action': 'Неизвестное действие',
    }
}

def get_text(language_code, key, **kwargs):
    """Get text in specified language with optional formatting"""
    if language_code not in LANGUAGES:
        language_code = 'uz_latin'  # Default language
    
    text = LANGUAGES[language_code].get(key, LANGUAGES['uz_latin'].get(key, key))
    
    # Format text with provided arguments
    if kwargs:
        try:
            text = text.format(**kwargs)
        except:
            pass
    
    return text

def get_language_keyboard():
    """Get language selection keyboard"""
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    
    btn = InlineKeyboardBuilder()
    btn.add(InlineKeyboardButton(
        text=LANGUAGES['uz_latin']['name'], 
        callback_data="lang_uz_latin"
    ))
    btn.add(InlineKeyboardButton(
        text=LANGUAGES['uz_cyrillic']['name'], 
        callback_data="lang_uz_cyrillic"
    ))
    btn.add(InlineKeyboardButton(
        text=LANGUAGES['russian']['name'], 
        callback_data="lang_russian"
    ))
    btn.adjust(1)
    return btn.as_markup()

def get_home_keyboard(language_code):
    """Get home menu keyboard in specified language"""
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    
    btn = InlineKeyboardBuilder()
    btn.add(InlineKeyboardButton(
        text=get_text(language_code, 'my_contracts'), 
        callback_data="contract_info"
    ))
    btn.add(InlineKeyboardButton(
        text=get_text(language_code, 'building_info'), 
        callback_data="building_info"
    ))
    btn.add(InlineKeyboardButton(
        text=get_text(language_code, 'change_language'), 
        callback_data="change_language"
    ))
    btn.adjust(1)
    return btn.as_markup()

def get_back_keyboard(language_code):
    """Get back button keyboard in specified language"""
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    
    btn = InlineKeyboardBuilder()
    btn.add(InlineKeyboardButton(
        text=get_text(language_code, 'back'), 
        callback_data="back"
    ))
    return btn.as_markup()