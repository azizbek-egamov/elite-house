"""
Shartnoma tahrirlash uchun alohida manager
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.urls import reverse
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from urllib.parse import urlencode
import json
import logging

from main.models import Client, City, Building, Home, Rasrochka
from utils.payment_schedule_manager import PaymentScheduleManager, ContractUpdateManager
from main.views import (
    build_contract_filter_params, 
    build_contract_filter_url, 
    get_contract_next_url,
    normalize_phone
)

logger = logging.getLogger(__name__)

@login_required
@csrf_exempt
def contract_edit_view(request, id):
    """
    Yangilangan shartnoma tahrirlash view funksiyasi
    PaymentScheduleManager bilan integratsiya qilingan
    """
    contract = get_object_or_404(Client, pk=id)
    
    # Get next URL for redirect with filters
    next_url = get_contract_next_url(request)
    filters, params_dict = build_contract_filter_params(request)
    filter_params = build_contract_filter_url(params_dict)
    
    if request.method == "POST":
        try:
            with transaction.atomic():
                # Get form data
                form_data = _extract_form_data(request.POST)
                
                # Validate form data
                validation_errors = _validate_contract_form_data(form_data, contract.id)
                if validation_errors:
                    for error in validation_errors:
                        messages.error(request, error)
                    return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                
                # Check if payment schedule needs to be updated
                payment_changes = PaymentScheduleManager.detect_significant_changes(contract, form_data)
                
                if payment_changes['has_changes'] and contract.status == "Rasmiylashtirilmoqda":
                    logger.info(f"Payment changes detected for contract {id}: {payment_changes['changes_list']}")
                    
                    # Show confirmation if this is not an AJAX request
                    if not request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        # For regular form submission, we'll proceed with the update
                        # The frontend should handle confirmation via JavaScript
                        pass
                    
                    # Update contract with payment schedule recreation
                    form_data['has_payment_changes'] = 'true'
                    updated_contract = ContractUpdateManager.update_contract_with_payment_schedule(
                        contract, form_data
                    )
                    
                    changes_text = ", ".join(payment_changes['changes_list'])
                    messages.success(request, f"Shartnoma va to'lov jadvali muvaffaqiyatli yangilandi. O'zgarishlar: {changes_text}")
                    
                else:
                    # Normal update without payment schedule changes
                    from .contract_helpers import update_contract_from_form_data
                    updated_contract = update_contract_from_form_data(contract, form_data)
                    messages.success(request, "Shartnoma muvaffaqiyatli yangilandi.")
                
                return redirect(next_url)
                
        except Exception as e:
            logger.error(f"Error updating contract {id}: {str(e)}")
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")
            return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
    
    # GET request - prepare data for template
    try:
        context = _prepare_edit_context(contract, filter_params, next_url)
        return render(request, "contract/edit.html", context)
        
    except Exception as e:
        logger.error(f"Error loading contract edit page {id}: {str(e)}")
        messages.error(request, f"Ma'lumotlarni yuklashda xatolik: {str(e)}")
        return redirect(reverse('contract'))

def _extract_form_data(post_data):
    """
    POST ma'lumotlaridan form data ni ajratib olish
    """
    return {
        'client_name': post_data.get("client_name", "").strip(),
        'client_phone': post_data.get("client_phone", "").strip(),
        'client_phone2': post_data.get("client_phone2", "").strip(),
        'client_passport': post_data.get("client_passport", "").strip(),
        'muddat': post_data.get("muddat", "").strip(),
        'location': post_data.get("location", "").strip(),
        'location2': post_data.get("location2", "").strip(),
        'heard': post_data.get("heard", "").strip(),
        'contract_number': post_data.get("contract_number", "").strip(),
        'client_payment': post_data.get("client_payment", "0"),
        'pay_date': post_data.get("pay_date", "15"),
        'client_adp': post_data.get("client_adp", "0"),
        'client_adp_plain': post_data.get("client_adp_plain", ""),
        'status': post_data.get("status", "Rasmiylashtirilmoqda"),
        'selected_seat': post_data.get("selected_seat", ""),
        'city_sel': post_data.get("city_sel", ""),
        'building_sel': post_data.get("building_sel", ""),
        'kvm_plain': post_data.get("kvm_plain", ""),
        'kvm': post_data.get("kvm", ""),
        'total_price_plain': post_data.get("total_price_plain", ""),
        'total_price': post_data.get("total_price", ""),
    }

def _validate_contract_form_data(form_data, contract_id):
    """
    Form ma'lumotlarini validatsiya qilish
    """
    errors = []
    
    # Required fields validation
    required_fields = {
        'client_name': 'Mijoz ismi',
        'client_phone': 'Telefon raqami',
        'client_passport': 'Passport ma\'lumotlari',
        'muddat': 'Passport berilgan sana',
        'location': 'Yashash manzili',
        'contract_number': 'Shartnoma raqami'
    }
    
    for field, field_name in required_fields.items():
        if not form_data.get(field):
            errors.append(f"{field_name} to'ldirilishi shart")
    
    # Contract number uniqueness check
    # contract_number = form_data.get('contract_number')
    # if contract_number:
    #     existing_contract = Client.objects.filter(contract=contract_number).exclude(id=contract_id).first()
    #     if existing_contract:
    #         errors.append("Bu shartnoma raqami allaqachon mavjud")
    
    # Payment data validation for "Rasmiylashtirilmoqda" status
    if form_data.get('status') == 'Rasmiylashtirilmoqda':
        try:
            payment_term = int(form_data.get('client_payment', 0))
            payment_date = int(form_data.get('pay_date', 15))
            
            if payment_term < 0 or payment_term > 120:
                errors.append("To'lov muddati 0 dan 120 oygacha bo'lishi kerak")
            
            if payment_date < 1 or payment_date > 30:
                errors.append("To'lov sanasi 1 dan 30 gacha bo'lishi kerak")
                
        except ValueError:
            errors.append("To'lov ma'lumotlarini to'g'ri kiriting")
    
    return errors

def _prepare_edit_context(contract, filter_params, next_url):
    """
    Edit sahifasi uchun kontekst tayyorlash
    """
    # Get all cities
    cities = City.objects.all()
    
    # Get all buildings
    buildings = Building.objects.all()
    
    # Prepare building data structure for JavaScript
    city_list = []
    for city in cities:
        city_list.append({
            "id": city.id,
            "name": city.name
        })
    
    building_list = []
    for building in buildings:
        building_list.append({
            "id": building.id,
            "name": building.name,
            "city": building.city.id if building.city else None,
            "padez_home": building.padez_home,
            "floor_count": building.floor,
            "padez": building.padez
        })
    
    # Get all homes with their contract status
    home_list = []
    for home in Home.objects.select_related('building', 'home').all():
        # Get contract status for this home
        contract_status = ""
        if home.home.busy:
            home_contract = Client.objects.filter(home=home).first()
            if home_contract:
                contract_status = home_contract.status
        
        # Calculate total price
        total_price = float(home.home.field) * float(home.home.price)
        
        home_list.append({
            "id": home.id,
            "building": home.building.id,
            "home_number": home.home.home_number,
            "padez_number": home.home.padez_number,
            "home_floor": home.home.home_floor,
            "field": str(home.home.field),
            "price": str(home.home.price),
            "total_price": total_price,
            "busy": "true" if home.home.busy else "false",
            "rooms": home.home.xona,
            "floor_plan": home.home.floor_plan.url if home.home.floor_plan else "",
            "floor_plan_drawing": home.home.floor_plan_drawing.url if home.home.floor_plan_drawing else "",
            "contract_status": contract_status
        })
    
    # Prepare result data for JavaScript
    result_data = {
        "city": city_list,
        "building": building_list,
        "home": home_list
    }
    
    # Current contract total price
    current_total_price = float(contract.home_price or 0)
    if contract.home and contract.home.home:
        current_total_price = float(contract.home.home.field) * float(contract.home.home.price)
    
    # Get current payment schedule for preview
    current_schedule = None
    try:
        current_schedule = PaymentScheduleManager.get_payment_schedule_preview(
            current_total_price,
            float(contract.payment or 0),
            int(contract.term or 0)
        )
    except Exception as e:
        logger.error(f"Error getting payment schedule preview: {e}")
    
    context = {
        "contract": contract,
        "cities": cities,
        "buildings": buildings,
        "result": json.dumps(result_data),
        "filter_params": filter_params,
        "next_url": next_url,
        "current_total_price": f"{current_total_price:,.0f}".replace(",", " "),
        "current_schedule": current_schedule,
        "current_schedule_json": json.dumps(current_schedule) if current_schedule else "null"
    }
    
    return context

@login_required
@csrf_exempt
def get_payment_schedule_preview_ajax(request):
    """
    AJAX orqali to'lov jadvali oldindan ko'rish
    """
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "POST method required"})
    
    try:
        data = json.loads(request.body)
        
        total_price = float(data.get('total_price', 0))
        initial_payment = float(data.get('initial_payment', 0))
        term = int(data.get('term', 0))
        
        if total_price <= 0:
            return JsonResponse({"success": False, "error": "Umumiy narx noto'g'ri"})
        
        schedule = PaymentScheduleManager.get_payment_schedule_preview(
            total_price, initial_payment, term
        )
        
        return JsonResponse({
            "success": True,
            "schedule": schedule
        })
        
    except Exception as e:
        logger.error(f"Error getting payment schedule preview: {e}")
        return JsonResponse({
            "success": False, 
            "error": f"Server xatoligi: {str(e)}"
        })

@login_required
@csrf_exempt
def check_payment_changes_ajax(request):
    """
    AJAX orqali to'lov o'zgarishlarini tekshirish
    """
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "POST method required"})
    
    try:
        data = json.loads(request.body)
        contract_id = data.get('contract_id')
        
        if not contract_id:
            return JsonResponse({"success": False, "error": "Contract ID required"})
        
        contract = get_object_or_404(Client, pk=contract_id)
        
        # Detect changes
        changes = PaymentScheduleManager.detect_significant_changes(contract, data)
        
        return JsonResponse({
            "success": True,
            "has_changes": changes['has_changes'],
            "changes": changes['changes_list'],
            "details": {
                "total_price_changed": changes['total_price_changed'],
                "initial_payment_changed": changes['initial_payment_changed'],
                "term_changed": changes['term_changed'],
                "m2_price_changed": changes['m2_price_changed']
            }
        })
        
    except Exception as e:
        logger.error(f"Error checking payment changes: {e}")
        return JsonResponse({
            "success": False, 
            "error": f"Server xatoligi: {str(e)}"
        })