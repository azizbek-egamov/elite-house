from main.models import Client
from .price_calculator import PriceCalculator

import logging

# Logging sozlamalari
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

def validate_contract_form_data(data, contract_id=None):
    """
    Shartnoma ma'lumotlarini tekshirish (yangilangan versiya)
    """
    errors = []
    
    # Debug: barcha ma'lumotlarni ko'rish
    logging.info("=== VALIDATION DEBUG ===")
    logging.info("All form data keys:", list(data.keys()))
    logging.info("All form data values:", data)
    
    # Agar faqat status va narx ma'lumotlari kelsa, bu status o'zgartirish
    # Mijoz ma'lumotlarini tekshirmaslik kerak
    form_keys = set(data.keys())
    status_only_fields = {'status', 'kvm_plain', 'total_price_plain', 'client_adp_plain'}
    
    is_status_only_update = form_keys.issubset(status_only_fields) and 'status' in form_keys
    
    logging.info(f"Is status only update: {is_status_only_update}")
    logging.info(f"Form keys: {form_keys}")
    logging.info(f"Status only fields: {status_only_fields}")
    
    if is_status_only_update:
        logging.info("This is a status-only update, skipping client info validation")
        
        # Faqat status ni tekshirish
        status = data.get('status')
        if not status or str(status).strip() == '':
            errors.append("Shartnoma holati to'ldirilishi shart")
        
        logging.info("=== VALIDATION RESULT (STATUS ONLY) ===")
        logging.info("Validation errors:", errors)
        logging.info("=====================================")
        return errors
    
    # To'liq form validation - barcha maydonlarni tekshirish
    logging.info("This is a full form update, validating all fields")
    
    # Mijoz ismi uchun turli xil field nomlarini tekshirish
    client_name_fields = ['client_name', 'name', 'mijoz_ismi', 'full_name']
    client_name = None
    for field in client_name_fields:
        if data.get(field) and str(data.get(field)).strip():
            client_name = str(data.get(field)).strip()
            logging.info(f"Found client name in field '{field}': {client_name}")
            break
    
    if not client_name:
        logging.info("Client name not found in any of these fields:", client_name_fields)
        errors.append("Mijoz ismi to'ldirilishi shart")
    
    # Telefon raqami uchun turli xil field nomlarini tekshirish
    phone_fields = ['client_phone', 'phone', 'telefon', 'phone_number', 'client_phone_number']
    client_phone = None
    for field in phone_fields:
        if data.get(field) and str(data.get(field)).strip():
            client_phone = str(data.get(field)).strip()
            logging.info(f"Found client phone in field '{field}': {client_phone}")
            break
    
    if not client_phone:
        logging.info("Client phone not found in any of these fields:", phone_fields)
        errors.append("Telefon raqami to'ldirilishi shart")
    
    # Status uchun turli xil field nomlarini tekshirish
    status_fields = ['status', 'contract_status', 'holat']
    status = None
    for field in status_fields:
        if data.get(field) and str(data.get(field)).strip():
            status = str(data.get(field)).strip()
            logging.info(f"Found status in field '{field}': {status}")
            break
    
    if not status:
        logging.info("Status not found in any of these fields:", status_fields)
        errors.append("Shartnoma holati to'ldirilishi shart")
    
    # Shartnoma raqami noyobligini tekshirish (agar mavjud bo'lsa)
    contract_number_fields = ['contract_number', 'contract', 'shartnoma_raqami']
    contract_number = None
    for field in contract_number_fields:
        if data.get(field) and str(data.get(field)).strip():
            contract_number = str(data.get(field)).strip()
            logging.info(f"Found contract number in field '{field}': {contract_number}")
            break
    
    if contract_number:
        existing_contract = Client.objects.filter(contract=contract_number)
        if contract_id:
            existing_contract = existing_contract.exclude(id=contract_id)
        
        if existing_contract.exists():
            errors.append("Bu shartnoma raqami allaqachon mavjud")
    
    # Raqamli maydonlarni tekshirish - faqat "Rasmiylashtirilmoqda" holati uchun
    if status == 'Rasmiylashtirilmoqda':
        # To'lov muddati
        payment_fields = ['client_payment', 'payment_period', 'muddat_oy']
        for field in payment_fields:
            client_payment = data.get(field)
            if client_payment and str(client_payment).strip():
                try:
                    client_payment_int = int(client_payment)
                    if client_payment_int < 0 or client_payment_int > 120:
                        errors.append("To'lov muddati 0 dan 120 gacha bo'lishi kerak")
                    break
                except (ValueError, TypeError):
                    errors.append("To'lov muddati raqam bo'lishi kerak")
                    break
        
        # To'lov sanasi
        pay_date_fields = ['pay_date', 'payment_date', 'tolov_sanasi']
        for field in pay_date_fields:
            pay_date = data.get(field)
            if pay_date and str(pay_date).strip():
                try:
                    pay_date_int = int(pay_date)
                    if pay_date_int < 1 or pay_date_int > 30:
                        errors.append("To'lov sanasi 1 dan 30 gacha bo'lishi kerak")
                    break
                except (ValueError, TypeError):
                    errors.append("To'lov sanasi raqam bo'lishi kerak")
                    break
        
        # Oldindan to'lov
        advance_fields = ['client_adp_plain', 'client_adp', 'advance_payment', 'oldindan_tolov']
        for field in advance_fields:
            client_adp = data.get(field)
            if client_adp and str(client_adp).strip():
                try:
                    client_adp_amount = PriceCalculator.parse_price_input(client_adp)
                    if client_adp_amount < 0:
                        errors.append("Oldindan to'lov manfiy bo'lishi mumkin emas")
                    break
                except (ValueError, TypeError):
                    errors.append("Oldindan to'lov raqam bo'lishi kerak")
                    break
    
    logging.info("=== VALIDATION RESULT (FULL FORM) ===")
    logging.info("Validation errors:", errors)
    logging.info("====================================")
    return errors

def validate_status_change(old_status, new_status, contract):
    """
    Validate status change rules
    """
    errors = []
    
    # Define allowed status transitions
    allowed_transitions = {
        'Rasmiylashtirilmoqda': ['Rasmiylashtirilgan', 'Bekor qilingan'],
        'Rasmiylashtirilgan': ['Rasmiylashtirilmoqda', 'Tugallangan', 'Bekor qilingan'],
        'Tugallangan': ['Rasmiylashtirilmoqda'],  # Allow reopening completed contracts
        'Bekor qilingan': ['Rasmiylashtirilmoqda']  # Allow reopening cancelled contracts
    }
    
    if old_status != new_status:
        if new_status not in allowed_transitions.get(old_status, []):
            errors.append(f"'{old_status}' holatidan '{new_status}' holatiga o'tish mumkin emas")
    
    return errors
