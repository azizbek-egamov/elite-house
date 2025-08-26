from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from main.models import Client, Rasrochka
import json
import logging
from datetime import datetime
from decimal import Decimal
from django.db import models

logger = logging.getLogger(__name__)

@csrf_exempt
@require_http_methods(["POST"])
@login_required
def update_payment_schedule(request, contract_id):
    """
    To'lov jadvalini yangilash funksiyasi
    """
    try:
        # Contract mavjudligini tekshirish
        contract = get_object_or_404(Client, id=contract_id)
        
        # JSON ma'lumotlarni olish
        data = json.loads(request.body)
        changes = data.get('changes', [])
        
        if not changes:
            return JsonResponse({
                'success': False,
                'message': 'Hech qanday o\'zgarish topilmadi'
            })
        
        # Har bir o'zgarishni saqlash
        updated_count = 0
        for change in changes:
            payment_id = change.get('id')
            new_amount = Decimal(str(change.get('amount', 0)))
            new_date = change.get('date')
            
            try:
                # To'lov yozuvini topish
                payment = Rasrochka.objects.get(id=payment_id, client=contract)
                
                # Faqat to'lanmagan to'lovlarni o'zgartirish
                if payment.qoldiq > 0 or payment.amount == 0:
                    # Miqdorni yangilash
                    old_amount = payment.amount
                    payment.amount = new_amount
                    
                    # Qoldiqni qayta hisoblash
                    if payment.amount_paid > new_amount:
                        # Agar to'langan summa yangi miqdordan ko'p bo'lsa
                        payment.amount_paid = new_amount
                        payment.qoldiq = 0
                    else:
                        payment.qoldiq = new_amount - payment.amount_paid
                    
                    # Sanani yangilash
                    if new_date:
                        try:
                            payment.date = datetime.strptime(new_date, '%Y-%m-%d').date()
                        except ValueError:
                            logger.warning(f"Invalid date format: {new_date}")
                    
                    payment.save()
                    updated_count += 1
                    
                    logger.info(f"Updated payment {payment_id}: amount {old_amount} -> {new_amount}")
                
            except Rasrochka.DoesNotExist:
                logger.warning(f"Payment {payment_id} not found")
                continue
            except Exception as e:
                logger.error(f"Error updating payment {payment_id}: {str(e)}")
                continue
        
        # Shartnoma qoldiqini qayta hisoblash
        update_contract_residual(contract)
        
        return JsonResponse({
            'success': True,
            'message': f'{updated_count} ta to\'lov muvaffaqiyatli yangilandi',
            'updated_count': updated_count
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Noto\'g\'ri JSON format'
        })
    except Exception as e:
        logger.error(f"Error in update_payment_schedule: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f'Xatolik yuz berdi: {str(e)}'
        })

@csrf_exempt
@require_http_methods(["POST"])
@login_required
def update_months_count(request, contract_id):
    """
    Oylar sonini yangilash funksiyasi
    """
    try:
        contract = get_object_or_404(Client, id=contract_id)
        
        data = json.loads(request.body)
        new_months_count = int(data.get('months_count', 0))
        
        if new_months_count < 1 or new_months_count > 120:
            return JsonResponse({
                'success': False,
                'message': 'Oylar soni 1 dan 120 gacha bo\'lishi kerak'
            })
        
        # Hozirgi oylar sonini olish
        current_payments = Rasrochka.objects.filter(
            client=contract, 
            month__gt=0
        ).order_by('month')
        
        current_months_count = current_payments.count()
        
        if new_months_count == current_months_count:
            return JsonResponse({
                'success': False,
                'message': 'Oylar soni o\'zgarmagan'
            })
        
        if new_months_count > current_months_count:
            # Yangi oylar qo'shish
            add_months_to_schedule(contract, current_months_count, new_months_count)
        else:
            # Oxirgi oylarni o'chirish
            remove_months_from_schedule(contract, new_months_count)
        
        # Shartnoma qoldiqini qayta hisoblash
        update_contract_residual(contract)
        
        return JsonResponse({
            'success': True,
            'message': f'Oylar soni {current_months_count} dan {new_months_count} ga o\'zgartirildi'
        })
        
    except Exception as e:
        logger.error(f"Error in update_months_count: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f'Xatolik yuz berdi: {str(e)}'
        })

def add_months_to_schedule(contract, current_count, new_count):
    """
    To'lov jadvaliga yangi oylar qo'shish
    """
    # Oxirgi oyning sanasini olish
    last_payment = Rasrochka.objects.filter(
        client=contract, 
        month__gt=0
    ).order_by('-month').first()
    
    if not last_payment:
        return
    
    # Yangi oylar uchun to'lov miqdorini hisoblash
    remaining_amount = contract.home_price - contract.payment
    monthly_amount = remaining_amount // new_count if new_count > 0 else 0
    
    # Yangi oylarni yaratish
    for month in range(current_count + 1, new_count + 1):
        # Sana hisoblash (har oy contract.pay_date sanasida)
        from dateutil.relativedelta import relativedelta
        payment_date = last_payment.date + relativedelta(months=month - current_count)
        
        Rasrochka.objects.create(
            client=contract,
            month=month,
            amount=monthly_amount,
            amount_paid=0,
            qoldiq=monthly_amount,
            date=payment_date
        )

def remove_months_from_schedule(contract, keep_months):
    """
    To'lov jadvalidan oxirgi oylarni o'chirish
    """
    # Faqat to'lanmagan oylarni o'chirish
    payments_to_remove = Rasrochka.objects.filter(
        client=contract,
        month__gt=keep_months,
        qoldiq__gt=0  # Faqat to'lanmagan to'lovlar
    )
    
    removed_count = payments_to_remove.count()
    payments_to_remove.delete()
    
    logger.info(f"Removed {removed_count} unpaid payments from contract {contract.id}")

def update_contract_residual(contract):
    """
    Shartnoma qoldiqini qayta hisoblash
    """
    total_paid = Rasrochka.objects.filter(client=contract).aggregate(
        total=models.Sum('amount_paid')
    )['total'] or 0
    
    contract.residual = contract.home_price - total_paid
    contract.save()
    
    logger.info(f"Updated contract {contract.id} residual to {contract.residual}")

@csrf_exempt
@require_http_methods(["POST"])
@login_required
def bulk_update_payments_schedule(request):
    """
    Bir nechta to'lovni bir vaqtda yangilash
    """
    try:
        data = json.loads(request.body)
        payment_ids = data.get('payment_ids', [])
        action = data.get('action', '')
        
        if not payment_ids:
            return JsonResponse({
                'success': False,
                'message': 'Hech qanday to\'lov tanlanmagan'
            })
        
        updated_count = 0
        
        if action == 'mark_paid':
            # Tanlangan to'lovlarni to'langan deb belgilash
            for payment_id in payment_ids:
                try:
                    payment = Rasrochka.objects.get(id=payment_id)
                    if payment.qoldiq > 0:
                        payment.amount_paid = payment.amount
                        payment.qoldiq = 0
                        payment.save()
                        updated_count += 1
                except Rasrochka.DoesNotExist:
                    continue
                    
        elif action == 'reset_payments':
            # Tanlangan to'lovlarni qayta tiklash
            for payment_id in payment_ids:
                try:
                    payment = Rasrochka.objects.get(id=payment_id)
                    payment.amount_paid = 0
                    payment.qoldiq = payment.amount
                    payment.save()
                    updated_count += 1
                except Rasrochka.DoesNotExist:
                    continue
        
        return JsonResponse({
            'success': True,
            'message': f'{updated_count} ta to\'lov yangilandi',
            'updated_count': updated_count
        })
        
    except Exception as e:
        logger.error(f"Error in bulk_update_payments_schedule: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f'Xatolik yuz berdi: {str(e)}'
        })
