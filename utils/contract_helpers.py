from decimal import Decimal
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from django.utils import timezone
from .price_calculator import PriceCalculator
import math
from django.db import transaction
import re

import logging

# Logging sozlamalari
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

def normalize_phone(phone):
    """Telefon raqamini normallash"""
    if not phone:
        return None
    # Float ko'rinishida kelsa, butun qismini olish
    if isinstance(phone, float):
        phone = str(int(phone))
    phone = str(phone)
    digits = re.sub(r'\D', '', phone)
    # Agar raqam 9 tadan ko'p bo'lsa, oxirgi 9 tasini olish
    if len(digits) > 9:
        digits = digits[-9:]
    if len(digits) == 9:
        return '+998' + digits
    elif len(digits) == 12 and digits.startswith('998'):
        return '+' + digits
    else:
        return None
    
def update_contract_status(contract, old_status, new_status):
    """
    Handle contract status changes and update related data
    """
    try:
        with transaction.atomic():
            # Import here to avoid circular imports
            from .models import Payment
            
            # Log status change
            logger.info(f"Contract {contract.contract} status changing from {old_status} to {new_status}")
            
            # Handle status-specific logic
            if new_status == "Tugallangan":
                # Mark all remaining payments as paid
                handle_contract_completion(contract)
                
            elif new_status == "Bekor qilingan":
                # Cancel all unpaid payments and free the home
                handle_contract_cancellation(contract)
                
            elif new_status == "Rasmiylashtirilgan" and old_status == "Rasmiylashtirilmoqda":
                # Finalize the contract
                handle_contract_finalization(contract)
                
            elif new_status == "Rasmiylashtirilmoqda" and old_status in ["Rasmiylashtirilgan", "Bekor qilingan"]:
                # Reactivate contract
                handle_contract_reactivation(contract)
            
            logger.info(f"Contract {contract.contract} status successfully changed to {new_status}")
            
    except Exception as e:
        logger.error(f"Error updating contract status: {str(e)}")
        raise

def recreate_payment_schedule_fixed(contract, new_payment_amount=None, new_term=None, new_total_price=None):
    """
    Enhanced payment schedule recreation with better handling
    Eski sanalarni saqlab qoladi, lekin to'lov miqdorlarini to'g'ri yangilaydi
    """
    from main.models import Rasrochka
    from django.utils import timezone
    from dateutil.relativedelta import relativedelta
    from datetime import timedelta
    import math
    
    logging.info(f"Recreating payment schedule for contract {contract.id}")
    
    # Store old payment dates but NOT paid amounts for major changes
    old_payments = list(Rasrochka.objects.filter(client=contract).order_by('month'))
    old_dates = {}
    old_paid_amounts = {}
    
    # Determine if this is a major change (status change or significant payment/term change)
    is_major_change = False
    
    # Check if payment amount changed significantly
    if new_payment_amount is not None and abs(contract.payment - new_payment_amount) > 1000:
        is_major_change = True
        logging.info(f"Major payment change detected: {contract.payment} -> {new_payment_amount}")
    
    # Check if term changed
    if new_term is not None and contract.term != new_term:
        is_major_change = True
        logging.info(f"Term change detected: {contract.term} -> {new_term}")
    
    # Check if total price changed significantly
    current_total = contract.home_price or 0
    if new_total_price is not None and abs(current_total - new_total_price) > 1000:
        is_major_change = True
        logging.info(f"Total price change detected: {current_total} -> {new_total_price}")
    
    # Only preserve paid amounts if it's NOT a major change
    if not is_major_change:
        for payment in old_payments:
            old_dates[payment.month] = payment.date
            if payment.amount_paid > 0:
                old_paid_amounts[payment.month] = payment.amount_paid
        logging.info(f"Minor change - preserved {len(old_paid_amounts)} paid amounts")
    else:
        # For major changes, only preserve dates, reset all payments
        for payment in old_payments:
            old_dates[payment.month] = payment.date
        logging.info(f"Major change - only preserved {len(old_dates)} payment dates, resetting all payments")
    
    # Determine new values
    payment_amount = new_payment_amount if new_payment_amount is not None else contract.payment
    term = new_term if new_term is not None else contract.term
    
    # Calculate total price
    if new_total_price is not None:
        total_price = new_total_price
    elif contract.home and contract.home.home:
        total_price = PriceCalculator.calculate_total_price(
            contract.home.home.field, 
            contract.home.home.price
        )
    else:
        total_price = contract.home_price or 0
    
    logging.info(f"Payment schedule parameters: payment={payment_amount}, term={term}, total={total_price}")
    
    # Delete old payment schedule
    Rasrochka.objects.filter(client=contract).delete()
    logging.info("Old payment schedule deleted")
    
    # Create new payment schedule
    if term == 0 or payment_amount >= total_price:
        # Full payment case
        logging.info("Creating full payment schedule")
        # For full payment, always mark as paid if it's the new amount
        paid_amount = payment_amount if is_major_change else old_paid_amounts.get(0, payment_amount)
        
        Rasrochka.objects.create(
            client=contract,
            amount=payment_amount,
            month=0,
            amount_paid=paid_amount,
            qoldiq=max(0, payment_amount - paid_amount),
            date=old_dates.get(0, contract.created)
        )
        contract.residual = 0
        contract.debt = False
        if payment_amount >= total_price:
            contract.status = "Tugallangan"
    else:
        # Installment payment case
        logging.info("Creating installment payment schedule")
        
        # Initial payment
        if payment_amount > 0:
            # For major changes, consider the new initial payment as paid
            if is_major_change:
                initial_paid = payment_amount  # Mark new initial payment as paid
            else:
                initial_paid = old_paid_amounts.get(0, 0)
            
            Rasrochka.objects.create(
                client=contract,
                amount=payment_amount,
                month=0,
                amount_paid=initial_paid,
                qoldiq=max(0, payment_amount - initial_paid),
                date=old_dates.get(0, contract.created)
            )
            logging.info(f"Created initial payment: amount={payment_amount}, paid={initial_paid}")
        
        # Calculate remaining amount and monthly payments
        remaining_amount = PriceCalculator.calculate_remaining_balance(total_price, payment_amount)
        monthly_payment = PriceCalculator.calculate_monthly_payment(remaining_amount, term)
        
        logging.info(f"Remaining amount: {remaining_amount}, Monthly payment: {monthly_payment}")
        
        # Create monthly payments
        remaining = remaining_amount
        for month in range(1, term + 1):
            if month == term:  # Last month gets remaining amount
                amount = remaining
            else:
                amount = min(monthly_payment, remaining)
            
            # Use old date if available, otherwise calculate new date
            if month in old_dates:
                payment_date = old_dates[month]
                logging.info(f"Using old date for month {month}: {payment_date}")
            else:
                # Calculate new payment date
                start_date = contract.created.replace(day=contract.pay_date or 15)
                payment_date = start_date + relativedelta(months=month)
                
                # Adjust for month-end dates
                try:
                    payment_date = payment_date.replace(day=contract.pay_date or 15)
                except ValueError:
                    last_day = (payment_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                    payment_date = payment_date.replace(day=last_day.day)
                logging.info(f"Calculated new date for month {month}: {payment_date}")
            
            # For major changes, reset all monthly payments to unpaid
            if is_major_change:
                old_paid = 0
            else:
                old_paid = old_paid_amounts.get(month, 0)
            
            Rasrochka.objects.create(
                client=contract,
                amount=amount,
                month=month,
                amount_paid=min(old_paid, amount),
                qoldiq=max(0, amount - old_paid),
                date=payment_date
            )
            
            logging.info(f"Created payment for month {month}: amount={amount}, paid={old_paid}, remaining={max(0, amount - old_paid)}")
            
            remaining -= amount
        
        contract.residual = remaining_amount
        contract.debt = True
        contract.oylik_tolov = monthly_payment
    
    # Update contract information
    contract.payment = payment_amount
    contract.term = term
    contract.home_price = total_price
    contract.count_month = term
    contract.save()
    
    logging.info(f"Payment schedule recreated successfully. New residual: {contract.residual}")

 
def update_contract_from_form_data(contract, form_data):
    """
    Enhanced contract update with proper status handling and payment schedule recreation
    """
    from main.models import Home, ClientInformation, Rasrochka
    import re
    
    logging.info(f"Updating contract {contract.id} with status: {form_data.get('status')}")
    
    old_status = contract.status
    new_status = form_data.get('status', contract.status)
    
    # Store old values for comparison
    old_payment = contract.payment
    old_term = contract.term
    old_home_price = contract.home_price
    old_kvm_price = contract.home.home.price if contract.home and contract.home.home else 0
    
    # Always update client information (allowed for all statuses)
    client = contract.client
    client.full_name = form_data.get('client_name', client.full_name)
    client.phone = normalize_phone(form_data.get('client_phone', client.phone))
    client.phone2 = normalize_phone(form_data.get('client_phone2', client.phone2))
    client.heard = form_data.get('heard', client.heard)
    client.save()
    
    # Update basic contract info
    contract.contract = form_data.get('contract_number', contract.contract)
    contract.passport = form_data.get('client_passport', contract.passport)
    contract.passport_muddat = form_data.get('muddat', contract.passport_muddat)
    contract.given = form_data.get('given', contract.given)
    contract.location = form_data.get('location', contract.location)
    contract.location2 = form_data.get('location2', contract.location2)
    contract.status = new_status
    
    logging.info(f"Status changed from {old_status} to {new_status}")
    
    # Handle status-specific updates
    if new_status == "Rasmiylashtirilmoqda":
        # Full editing allowed - update all fields
        logging.info("Status is 'Rasmiylashtirilmoqda' - updating all fields")
        
        # Variables to track changes
        payment_schedule_needs_update = False
        new_payment = old_payment
        new_term = old_term
        new_total_price = old_home_price
        
        # Update KVM price if provided
        kvm_val = form_data.get('kvm_plain') or form_data.get('kvm')
        if kvm_val:
            try:
                new_kvm_price = float(str(kvm_val).replace(' ', '').replace(',', '.'))
                if contract.home and contract.home.home:
                    # Check for significant price change (more than 1000 som difference)
                    if abs(contract.home.home.price - new_kvm_price) > 1000:
                        logging.info(f"KVM price changed significantly from {contract.home.home.price} to {new_kvm_price}")
                        contract.home.home.price = new_kvm_price
                        contract.home.home.save()
                        
                        # Recalculate total price
                        new_total_price = PriceCalculator.calculate_total_price(
                            contract.home.home.field, new_kvm_price
                        )
                        contract.home_price = new_total_price
                        payment_schedule_needs_update = True
                        logging.info(f"New total price: {new_total_price}")
            except (ValueError, TypeError) as e:
                logging.info(f"Error parsing KVM price: {e}")
        
        # Update total price if provided directly
        total_price_val = form_data.get('total_price_plain') or form_data.get('total_price')
        if total_price_val:
            try:
                direct_total_price = float(str(total_price_val).replace(' ', '').replace(',', '.'))
                # Check for significant price change (more than 1000 som difference)
                if abs(contract.home_price - direct_total_price) > 1000:
                    logging.info(f"Total price changed significantly from {contract.home_price} to {direct_total_price}")
                    new_total_price = direct_total_price
                    contract.home_price = new_total_price
                    
                    # Update KVM price based on total price
                    if contract.home and contract.home.home and contract.home.home.field > 0:
                        new_kvm_price = new_total_price / contract.home.home.field
                        contract.home.home.price = new_kvm_price
                        contract.home.home.save()
                        logging.info(f"Updated KVM price to: {new_kvm_price}")
                    
                    payment_schedule_needs_update = True
            except (ValueError, TypeError) as e:
                logging.info(f"Error parsing total price: {e}")
        
        # Update payment information
        client_adp_val = form_data.get('client_adp_plain') or form_data.get('client_adp')
        if client_adp_val:
            try:
                new_payment = PriceCalculator.parse_price_input(client_adp_val)
                # Check for significant payment change (more than 1000 som difference)
                if abs(contract.payment - new_payment) > 1000:
                    logging.info(f"Payment changed significantly from {contract.payment} to {new_payment}")
                    payment_schedule_needs_update = True
            except (ValueError, TypeError) as e:
                logging.info(f"Error parsing payment: {e}")
        
        # Update term
        client_payment_val = form_data.get('client_payment')
        if client_payment_val:
            try:
                new_term = int(client_payment_val)
                if contract.term != new_term:  # Any term change triggers update
                    logging.info(f"Term changed from {contract.term} to {new_term}")
                    payment_schedule_needs_update = True
            except (ValueError, TypeError) as e:
                logging.info(f"Error parsing term: {e}")
        
        # Update pay date
        new_pay_date = int(form_data.get('pay_date', contract.pay_date) or 15)
        contract.pay_date = new_pay_date
        
        # Debug: Check if payment schedule needs update
        logging.info(f"Payment schedule needs update: {payment_schedule_needs_update}")
        logging.info(f"Old values - payment: {old_payment}, term: {old_term}, price: {old_home_price}")
        logging.info(f"New values - payment: {new_payment}, term: {new_term}, price: {new_total_price}")
        
        # Recreate payment schedule if needed
        if payment_schedule_needs_update:
            logging.info("Payment schedule needs update - recreating...")
            with transaction.atomic():
                recreate_payment_schedule_fixed(
                    contract, 
                    new_payment_amount=new_payment, 
                    new_term=new_term, 
                    new_total_price=new_total_price
                )
                logging.info("Payment schedule recreated successfully")
        else:
            logging.info("No significant changes detected - saving contract without schedule update")
            contract.save()
            
    elif new_status == "Tugallangan":
        # Complete all payments
        if old_status != "Tugallangan":
            logging.info("Completing all payments for finished contract")
            payments = Rasrochka.objects.filter(client=contract, qoldiq__gt=0)
            for payment in payments:
                payment.amount_paid = payment.amount
                payment.qoldiq = 0
                payment.pay_date = timezone.now()
                payment.save()
            
            contract.residual = 0
            contract.debt = False
            
            # Ensure home is marked as busy
            if contract.home and contract.home.home:
                contract.home.home.busy = True
                contract.home.home.save()
                
    elif new_status == "Bekor qilingan":
        # Cancel contract and free the home
        if old_status != "Bekor qilingan":
            logging.info("Cancelling contract and freeing home")
            if contract.home and contract.home.home:
                contract.home.home.busy = False
                contract.home.home.save()
            
            contract.residual = 0
            contract.debt = False
    
    # Save contract
    contract.save()
    logging.info(f"Contract {contract.id} updated successfully")
    return contract



def get_contract_total_price(contract):
    """
    Get total price for contract
    """
    if contract.home and contract.home.home:
        return PriceCalculator.calculate_total_price(
            contract.home.home.field,
            contract.home.home.price
        )
    return contract.home_price or 0

def update_contract_home_price(contract):
    """
    Update contract home price based on current home information
    """
    if contract.home and contract.home.home:
        new_price = PriceCalculator.calculate_total_price(
            contract.home.home.field,
            contract.home.home.price
        )
        contract.home_price = new_price
        contract.save()
        return new_price
    return contract.home_price or 0

def validate_contract_status_change(contract, new_status):
    """
    Validate if status change is allowed
    """
    old_status = contract.status
    
    # Define business rules for status changes
    allowed_changes = {
        'Rasmiylashtirilmoqda': ['Rasmiylashtirilgan', 'Bekor qilingan'],
        'Rasmiylashtirilgan': ['Rasmiylashtirilmoqda', 'Tugallangan', 'Bekor qilingan'],
        'Tugallangan': ['Rasmiylashtirilmoqda'],
        'Bekor qilingan': ['Rasmiylashtirilmoqda']
    }
    
    if old_status == new_status:    
        return True, "Status o'zgartirilmadi"
    
    if new_status in allowed_changes.get(old_status, []):
        return True, f"Status '{old_status}' dan '{new_status}' ga o'zgartirildi"
    else:
        return False, f"'{old_status}' holatidan '{new_status}' holatiga o'tish mumkin emas"


