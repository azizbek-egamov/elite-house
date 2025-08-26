"""
To'lov jadvali boshqaruvi uchun yordamchi funksiyalar
"""
from decimal import Decimal
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from django.utils import timezone
from django.db import transaction
import math
import logging

logger = logging.getLogger(__name__)

class PaymentScheduleManager:
    """
    To'lov jadvalini boshqarish uchun klass
    """
    
    @staticmethod
    def detect_significant_changes(contract, new_data):
        """
        Muhim o'zgarishlarni aniqlash
        """
        changes = {
            'has_changes': False,
            'total_price_changed': False,
            'initial_payment_changed': False,
            'term_changed': False,
            'm2_price_changed': False,
            'changes_list': []
        }
        
        # Parse new values
        new_total_price = PaymentScheduleManager._parse_price(new_data.get('total_price_plain') or new_data.get('total_price'))
        new_initial_payment = PaymentScheduleManager._parse_price(new_data.get('client_adp_plain') or new_data.get('client_adp'))
        new_term = new_data.get('client_payment')
        try:
            new_term = int(new_term)
        except:
            new_term = contract.term or 0  # Avvalgi qiymatdan foydalanish
        new_m2_price = PaymentScheduleManager._parse_price(new_data.get('kvm_plain') or new_data.get('kvm'))
        
        # Current values
        current_total_price = float(contract.home_price or 0)
        current_initial_payment = float(contract.payment or 0)
        current_term = int(contract.term or 0)
        current_m2_price = float(contract.home.home.price if contract.home and contract.home.home else 0)
        
        # Check for significant changes (more than 1000 som difference or any term change)
        if abs(new_total_price - current_total_price) > 1000:
            changes['total_price_changed'] = True
            changes['changes_list'].append(f"Umumiy narx: {current_total_price:,.0f} → {new_total_price:,.0f}")
            
        if abs(new_initial_payment - current_initial_payment) > 1000:
            changes['initial_payment_changed'] = True
            changes['changes_list'].append(f"Boshlang'ich to'lov: {current_initial_payment:,.0f} → {new_initial_payment:,.0f}")
            
        if new_term != current_term:
            changes['term_changed'] = True
            changes['changes_list'].append(f"To'lov muddati: {current_term} oy → {new_term} oy")
            
        if abs(new_m2_price - current_m2_price) > 1000:
            changes['m2_price_changed'] = True
            changes['changes_list'].append(f"M² narxi: {current_m2_price:,.0f} → {new_m2_price:,.0f}")
        
        changes['has_changes'] = any([
            changes['total_price_changed'],
            changes['initial_payment_changed'], 
            changes['term_changed'],
            changes['m2_price_changed']
        ])
        
        return changes
    
    @staticmethod
    def recreate_payment_schedule(contract, new_data, preserve_paid_amounts=True):
        """
        To'lov jadvalini qayta yaratish
        """
        from main.models import Rasrochka
        
        logger.info(f"Recreating payment schedule for contract {contract.id}")
        
        # Parse new values
        new_total_price = PaymentScheduleManager._parse_price(new_data.get('total_price_plain') or new_data.get('total_price'))
        new_initial_payment = PaymentScheduleManager._parse_price(new_data.get('client_adp_plain') or new_data.get('client_adp'))
        new_term = int(new_data.get('client_payment', 0))
        new_pay_date = int(new_data.get('pay_date', 15))
        
        # Detect if this is a major change
        changes = PaymentScheduleManager.detect_significant_changes(contract, new_data)
        is_major_change = changes['has_changes']
        
        logger.info(f"Major change detected: {is_major_change}")
        if is_major_change:
            logger.info(f"Changes: {', '.join(changes['changes_list'])}")
        
        # Store old payment data
        old_payments = {}
        old_dates = {}
        
        if preserve_paid_amounts:
            existing_payments = Rasrochka.objects.filter(client=contract).order_by('month')
            for payment in existing_payments:
                old_dates[payment.month] = payment.date
                if not is_major_change and payment.amount_paid > 0:
                    # Only preserve paid amounts for minor changes
                    old_payments[payment.month] = payment.amount_paid
                    logger.info(f"Preserved payment for month {payment.month}: {payment.amount_paid}")
        
        # Delete old payment schedule
        with transaction.atomic():
            Rasrochka.objects.filter(client=contract).delete()
            logger.info("Old payment schedule deleted")
            
            # Create new payment schedule
            if new_term == 0 or new_initial_payment >= new_total_price:
                # Full payment case
                logger.info("Creating full payment schedule")
                
                # For major changes, mark as paid if it's the new amount
                paid_amount = new_initial_payment if is_major_change else old_payments.get(0, new_initial_payment)
                
                Rasrochka.objects.create(
                    client=contract,
                    amount=new_initial_payment,
                    month=0,
                    amount_paid=paid_amount,
                    qoldiq=max(0, new_initial_payment - paid_amount),
                    date=old_dates.get(0, contract.created)
                )
                
                contract.residual = 0
                contract.debt = False
                if new_initial_payment >= new_total_price:
                    contract.status = "Tugallangan"
                    
            else:
                # Installment payment case
                logger.info("Creating installment payment schedule")
                
                # Initial payment
                if new_initial_payment > 0:
                    if is_major_change:
                        initial_paid = new_initial_payment  # Mark new initial payment as paid for major changes
                    else:
                        initial_paid = old_payments.get(0, 0)
                    
                    Rasrochka.objects.create(
                        client=contract,
                        amount=new_initial_payment,
                        month=0,
                        amount_paid=initial_paid,
                        qoldiq=max(0, new_initial_payment - initial_paid),
                        date=old_dates.get(0, contract.created)
                    )
                    logger.info(f"Created initial payment: amount={new_initial_payment}, paid={initial_paid}")
                
                # Calculate remaining amount and monthly payments
                remaining_amount = max(0, new_total_price - new_initial_payment)
                monthly_payment = PaymentScheduleManager._calculate_monthly_payment(remaining_amount, new_term)
                
                logger.info(f"Remaining amount: {remaining_amount}, Monthly payment: {monthly_payment}")
                
                # Create monthly payments
                remaining = remaining_amount
                for month in range(1, new_term + 1):
                    if month == new_term:  # Last month gets remaining amount
                        amount = remaining
                    else:
                        amount = min(monthly_payment, remaining)
                    
                    # Use old date if available, otherwise calculate new date
                    if month in old_dates:
                        payment_date = old_dates[month]
                        logger.info(f"Using old date for month {month}: {payment_date}")
                    else:
                        # Calculate new payment date
                        start_date = contract.created.replace(day=new_pay_date)
                        payment_date = start_date + relativedelta(months=month)
                        
                        # Adjust for month-end dates
                        try:
                            payment_date = payment_date.replace(day=new_pay_date)
                        except ValueError:
                            last_day = (payment_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                            payment_date = payment_date.replace(day=last_day.day)
                        logger.info(f"Calculated new date for month {month}: {payment_date}")
                    
                    # For major changes, reset all monthly payments to unpaid
                    if is_major_change:
                        old_paid = 0
                    else:
                        old_paid = old_payments.get(month, 0)
                    
                    Rasrochka.objects.create(
                        client=contract,
                        amount=amount,
                        month=month,
                        amount_paid=min(old_paid, amount),
                        qoldiq=max(0, amount - old_paid),
                        date=payment_date
                    )
                    
                    logger.info(f"Created payment for month {month}: amount={amount}, paid={old_paid}, remaining={max(0, amount - old_paid)}")
                    
                    remaining -= amount
                    if remaining <= 0:
                        break
                
                contract.residual = remaining_amount
                contract.debt = True
                contract.oylik_tolov = monthly_payment
            
            # Update contract information
            contract.payment = new_initial_payment
            contract.term = new_term
            contract.home_price = new_total_price
            contract.count_month = new_term
            contract.pay_date = new_pay_date
            contract.save()
            
            logger.info(f"Payment schedule recreated successfully. New residual: {contract.residual}")
            
        return True
    
    @staticmethod
    def _parse_price(price_input):
        """
        Narx inputini parse qilish
        """
        if not price_input:
            return 0.0
        
        if isinstance(price_input, str):
            price_str = price_input.replace(' ', '').replace(',', '.')
            try:
                return float(price_str)
            except ValueError:
                return 0.0
        
        try:
            return float(price_input)
        except (ValueError, TypeError):
            return 0.0
    
    @staticmethod
    def _calculate_monthly_payment(remaining_amount, months):
        """
        Oylik to'lovni hisoblash
        """
        if not months or months <= 0:
            return 0
        
        monthly = remaining_amount / months
        # 1000 so'mga yaxlitlash
        return math.floor(monthly / 1000) * 1000
    
    @staticmethod
    def get_payment_schedule_preview(total_price, initial_payment, term):
        """
        To'lov jadvali oldindan ko'rish uchun ma'lumot
        """
        if not total_price or total_price <= 0:
            return None
        
        schedule = {
            'total_price': total_price,
            'initial_payment': initial_payment,
            'term': term,
            'payments': [],
            'summary': {}
        }
        
        if term == 0 or initial_payment >= total_price:
            # Full payment case
            schedule['payments'].append({
                'month': 0,
                'type': 'full',
                'amount': total_price,
                'description': 'To\'liq to\'lov'
            })
            schedule['summary'] = {
                'total_amount': total_price,
                'payment_type': 'Bir martalik'
            }
        else:
            # Installment payment case
            remaining_amount = max(0, total_price - initial_payment)
            monthly_payment = PaymentScheduleManager._calculate_monthly_payment(remaining_amount, term)
            
            # Initial payment
            if initial_payment > 0:
                schedule['payments'].append({
                    'month': 0,
                    'type': 'initial',
                    'amount': initial_payment,
                    'description': 'Boshlang\'ich to\'lov'
                })
            
            # Monthly payments
            remaining = remaining_amount
            for month in range(1, term + 1):
                if month == term:
                    amount = remaining
                else:
                    amount = min(monthly_payment, remaining)
                
                schedule['payments'].append({
                    'month': month,
                    'type': 'final' if month == term else 'monthly',
                    'amount': amount,
                    'description': 'Yakuniy to\'lov' if month == term else f'{month}-oy'
                })
                
                remaining -= amount
                if remaining <= 0:
                    break
            
            schedule['summary'] = {
                'total_amount': total_price,
                'initial_payment': initial_payment,
                'monthly_average': monthly_payment,
                'payment_type': 'Muddatli'
            }
        
        return schedule

class ContractUpdateManager:
    """
    Shartnoma yangilash uchun klass
    """
    
    @staticmethod
    def update_contract_with_payment_schedule(contract, form_data):
        """
        Shartnomani to'lov jadvali bilan birga yangilash
        """
        from utils.contract_helpers import update_contract_from_form_data
        
        logger.info(f"Updating contract {contract.id} with payment schedule management")
        
        # Check if payment schedule needs to be recreated
        has_payment_changes = form_data.get('has_payment_changes') == 'true'
        
        if has_payment_changes and contract.status == "Rasmiylashtirilmoqda":
            logger.info("Payment changes detected, will recreate payment schedule")
            
            # First update the contract basic info
            updated_contract = update_contract_from_form_data(contract, form_data)
            
            # Then recreate payment schedule
            PaymentScheduleManager.recreate_payment_schedule(
                updated_contract, 
                form_data, 
                preserve_paid_amounts=True
            )
            
            return updated_contract
        else:
            # Normal update without payment schedule changes
            logger.info("No payment changes, updating contract normally")
            return update_contract_from_form_data(contract, form_data)
