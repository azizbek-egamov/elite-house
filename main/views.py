from django.shortcuts import render, redirect, HttpResponse, HttpResponseRedirect, get_object_or_404
from django.http import JsonResponse, FileResponse
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from main.models import *
from django.contrib import messages
import json
import re
import math
import asyncio
import aiohttp
import openpyxl
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from django.db.models import Sum, Q, Max
from django.utils.timezone import now
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from io import BytesIO
from xhtml2pdf import pisa
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration
from django.urls import get_resolver
from django.template.loader import render_to_string
from functools import wraps
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.http import require_http_methods, require_POST
import os
import tempfile
from PIL import Image
from django.conf import settings
import base64
import io

import json
import calendar
from django.db.models import Sum
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth
from django.http import HttpResponse
from django.template.loader import get_template
from django.db import transaction

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from django.utils.encoding import smart_str

import logging
logger = logging.getLogger(__name__)

from utils.price_calculator import PriceCalculator
from utils.form_validators import validate_contract_form_data
from utils.contract_helpers import recreate_payment_schedule_fixed, get_contract_total_price

from dateutil.relativedelta import relativedelta
import calendar

# Custom decorator for user authentication and username check
def user_passes_test(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if request.user.username == "financeadmin":
            return redirect("login")
        return view_func(request, *args, **kwargs)
    
    return _wrapped_view

def build_contract_filter_params(request):
    """Build filter parameters from request for contracts"""
    filters = {}
    params_dict = {}
    
    city_id = request.GET.get("city")
    building_id = request.GET.get("building")
    debt_status = request.GET.get("debt")
    status = request.GET.get("status")
    q = request.GET.get("q")
    
    if city_id and city_id.isdigit():
        filters["home__building__city__id"] = city_id
        params_dict["city"] = city_id
        
    if building_id and building_id.isdigit():
        filters["home__building__id"] = building_id
        params_dict["building"] = building_id
        
    if debt_status:
        filters['debt'] = debt_status == "true"
        params_dict["debt"] = debt_status
        
    if status and status in ["0", "1", "2", "3"]:
        status_map = {
            "0": "Bekor qilingan",
            "1": "Rasmiylashtirilmoqda", 
            "2": "Rasmiylashtirilgan",
            "3": "Tugallangan",
        }
        filters["status"] = status_map[status]
        params_dict["status"] = status
        
    if q:
        params_dict["q"] = q
    
    return filters, params_dict

def build_contract_filter_url(params_dict):
    """Build filter URL from parameters dictionary for contracts"""
    if not params_dict:
        return ""
    
    url_parts = []
    for key, value in params_dict.items():
        url_parts.append(f"{key}={value}")
    
    return "?" + "&".join(url_parts)

def build_contract_next_url(request):
    """Build next URL with current filters for contracts"""
    filters, params_dict = build_contract_filter_params(request)
    base_url = reverse('contract')
    if params_dict:
        return f"{base_url}?{urlencode(params_dict)}"
    return base_url

def get_contract_next_url(request):
    """Get the next URL from request parameters for contracts"""
    next_url = request.GET.get('next', '')
    if next_url:
        return unquote(next_url)
    return reverse('contract')

def tushum_view(request):
    today = timezone.now().date()
    one_week_ago = today - timedelta(days=7)
    one_month_ago = today - timedelta(days=30)

    sotuv = Rasrochka.objects.all()

    # Tushumlarni hisoblash (date yoki pay_date bo'yicha)
    kunlik_tushum = sotuv.filter(
        amount_paid__gt=0,
        pay_date__date=today
    ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0

    haftalik_tushum = sotuv.filter(
        amount_paid__gt=0,
        pay_date__date__gte=one_week_ago
    ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0

    oylik_tushum = sotuv.filter(
        amount_paid__gt=0,
        pay_date__date__gte=one_month_ago
    ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0

    umumiy = sotuv.filter(
        amount_paid__gt=0
    ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0

    return {
        "status": sotuv.exists(),
        "kunlik_tushum": "{:,}".format(int(kunlik_tushum)).replace(",", " "),
        "haftalik_tushum": "{:,}".format(int(haftalik_tushum)).replace(",", " "),
        "oylik_tushum": "{:,}".format(int(oylik_tushum)).replace(",", " "),
        "umumiy": "{:,}".format(int(umumiy)).replace(",", " "),
    }

@login_required(login_url='login')
def HomePage(request):
    # numbers = [
    #     1, 1, 2, 2, 2, 3,
    #     1, 1, 2, 2, 2, 3,
    #     1, 1, 2, 2, 2, 3,
    #     1, 1, 2, 2, 2, 3,
    #     1, 1, 2, 2, 2, 3,
    #     1, 1, 2, 2, 2, 3,
    #     1, 1, 2, 2, 2, 3
    # ]


    # homes = Home.objects.filter(building__id=39).order_by('created')
    # for i, home in enumerate(homes):
    #     if i < len(numbers):
    #         home.home.xona = numbers[i]
    #         home.home.save()
    #     else:
    #         break  # Agar numbers ro'yxati tugasa, to'xtatamiz
        
    if request.user.username == "ceoadmin":
        # Get expense data
        logger.info("HomePage view is running")
        today = timezone.now().date()
        one_week_ago = today - timedelta(days=7)
        one_month_ago = today - timedelta(days=30)

        try:
            # Daily expenses for the last 7 days
            daily_expenses = Expense.objects.filter(
                created__date__gte=one_week_ago
            ).annotate(
                date=TruncDate('created')
            ).values('date').annotate(
                total=Sum('amount')
            ).order_by('date')

            # Monthly expenses by type
            expense_by_type = Expense.objects.filter(
                created__date__gte=one_month_ago
            ).values(
                'expense_type__name'
            ).annotate(
                total=Sum('amount')
            ).order_by('-total')

            # Building expenses
            building_expenses = Expense.objects.filter(
                created__date__gte=one_month_ago,
                building__isnull=False
            ).values(
                'building__name'
            ).annotate(
                total=Sum('amount')
            ).order_by('-total')

            # Format expense data for charts
            expense_data = {
                'daily': {
                    'dates': [expense['date'].strftime('%Y-%m-%d') for expense in daily_expenses],
                    'amounts': [float(expense['total']) for expense in daily_expenses]
                },
                'by_type': {
                        'types': [expense['expense_type__name'] or 'Nomalum' for expense in expense_by_type],
                    'amounts': [float(expense['total']) for expense in expense_by_type]
                },
                'by_building': {
                        'buildings': [expense['building__name'] or 'Nomalum' for expense in building_expenses],
                    'amounts': [float(expense['total']) for expense in building_expenses]
                }
            }
        except Exception as e:
            logger.info(f"Error processing expense data: {e}")
            expense_data = {
                'daily': {'dates': [], 'amounts': []},
                'by_type': {'types': [], 'amounts': []},
                'by_building': {'buildings': [], 'amounts': []}
            }

        # Get other data for the template
        context = {
            'tushum': tushum_view(request),
            'client_count': ClientInformation.objects.count(),
            'building_count': Building.objects.count(),
            'month_client': ClientInformation.objects.filter(created__month=timezone.now().month).count(),
            'contract': Client.objects.filter(status='Rasmiylashtirilgan').count(),
            'contract_f': Client.objects.filter(status='Tugallangan').count(),
            'qarz': Client.objects.filter(debt=True).aggregate(total=Sum('residual'))['total'] or 0,
            'debtors': {
                'debtor': Client.objects.filter(debt=True).count(),
                'nodebtor': Client.objects.filter(debt=False).count()
            },
            'kuzatuv': [
                ClientInformation.objects.filter(heard='Instagramda').count(),
                ClientInformation.objects.filter(heard='Telegramda').count(),
                ClientInformation.objects.filter(heard='YouTubeda').count(),
                ClientInformation.objects.filter(heard='Odamlar orasida').count(),
                ClientInformation.objects.filter(heard='Xech qayerda').count()
            ],
            'week_list': [d.strftime('%Y-%m-%d') for d in [(today - timedelta(days=x)) for x in range(6, -1, -1)]],
            'week_client': [ClientInformation.objects.filter(created__date=d).count() for d in [(today - timedelta(days=x)) for x in range(6, -1, -1)]],
            'bino_name': [b.name for b in Building.objects.all()],
            'bino_city': [b.city.name for b in Building.objects.all()],
            'home_ch': [
                round(
                    (Home.objects.filter(building=b, home__busy=True).count() / total) * 100
                ) if (total := Home.objects.filter(building=b).count()) > 0 else 0
                for b in Building.objects.all()
            ],
            'expense_data': json.dumps(expense_data)
        }

        return render(request, 'index.html', context)
    else:
        return render(request, 'index.html')

@user_passes_test
def CityPage(request):
    cities = City.objects.order_by("-created").all()

    return render(
        request=request,
        template_name="city/city.html",
        context={"city": cities, 'buildings_count': Building.objects.count(), 'today_cities': City.objects.filter(created__date=datetime.now().date()).count()},
    )

@user_passes_test
def CityCreate(request):
    if request.method == "POST":
        city_name = request.POST.get("city")
        if city_name:
            City.objects.create(name=city_name)
            messages.success(request, "Shahar muvaffaqiyatli yaratildi.")
            return redirect("city")
        else:
            messages.error(request, "Shahar nomi kiritilmadi.")

    return render(
        request=request,
        template_name="city/create.html",
    )

@user_passes_test
def CityEdit(request, id):
    city = get_object_or_404(City, pk=id)

    if request.method == "POST":
        name = request.POST.get("city")
        if name:
            city.name = name
            city.save()
            messages.success(request, "Shahar muvaffaqiyatli tahrirlandi.")
            return redirect("city")
        else:
            messages.error(request, "Shahar nomi kiritilmadi.")

    return render(
        request=request,
        template_name="city/edit.html",
        context={"city": city, "error": False},
    )

@user_passes_test
def CityDelete(request, id):
    city = get_object_or_404(City, pk=id)
    
    # Check if city has related buildings
    if Building.objects.filter(city=city).exists():
        return JsonResponse({
            "ok": False, 
            "message": "Bu shaharga bog'langan binolar mavjud. Avval ularni o'chiring."
        })
        
    city.delete()
    messages.success(request, "Shahar muvaffaqiyatli o'chirildi.")
    return JsonResponse({"ok": True})

@user_passes_test
def BuildingPage(request):
    # Get filter parameters
    city_id = request.GET.get("city")
    status = request.GET.get("status")
    
    # Build filters dictionary
    filters = {}
    if city_id and city_id.isdigit():
        filters["city__id"] = city_id
    if status:
        filters['status'] = True if str(status) == 'true' else False

    # Apply filters
    if filters:
        buildings = Building.objects.filter(**filters).order_by("-created")
    else:
        buildings = Building.objects.all().order_by("-created")

    # Build filter parameters string for pagination
    filter_params = ""
    param_count = 0
    for param, value in request.GET.items():
        if param != 'page':  # Exclude page parameter
            if param_count == 0:
                filter_params += f"?{param}={value}"
            else:
                filter_params += f"&{param}={value}"
            param_count += 1

    return render(
        request=request,
        template_name="building/building.html",
        context={
            "building": buildings,
            "city_filter": City.objects.all(),
            "active_buildings": Building.objects.filter(status=True).count(),
            "total_homes": Home.objects.all().count(),
            "today_buildings": Building.objects.filter(created__date=datetime.now().date()).count(),
            "filter_params": filter_params,
            "selected_city": int(city_id) if city_id and city_id.isdigit() else None,
            "selected_status": status,
        },
    )

@user_passes_test
def BuildingCreate(request):
    if request.method == "POST":
        home_count = request.POST.getlist("home_count")
        name = request.POST.get("building")
        padez_count = request.POST.get("padez_count")
        city_pk = request.POST.get("city_sel")
        floor = request.POST.get("floor")
        location = request.POST.get("building_location")
        code = request.POST.get("building_code")

        if not name:
            messages.error(request, "Bino nomi kiritilmadi.")
            return redirect("building-create")

        if not city_pk:
            messages.error(request, "Shahar tanlanmadi.")
            return redirect("building-create")

        city = City.objects.filter(pk=city_pk).first()
        if city:
            b = Building.objects.create(
                name=name,
                padez=padez_count,
                padez_home=home_count,
                floor=floor,
                city=city,
            )
            b.code = code
            b.location = location
            b.save()
            messages.success(request, "Bino muvaffaqiyatli yaratildi.")
            return redirect("building")
        else:
            messages.error(request, "Tanlangan shahar topilmadi.")

    cities = City.objects.all()
    city_list = []
    for c in cities:
        city_list.append({"id": c.pk, "name": c.name})
    return render(
        request=request,
        template_name="building/create.html",
        context={
            "status": cities.exists(),
            "city": cities,
            "city_list": city_list,
        },
    )

@user_passes_test
def BuildingEdit(request, id):
    """Edit building with filter preservation using next parameter"""
    building = get_object_or_404(Building, pk=id)

    if request.method == "POST":
        home_count = request.POST.getlist("home_count")
        name = request.POST.get("building")
        padez_count = request.POST.get("padez_count")
        city_pk = request.POST.get("city_sel")
        floor = request.POST.get("floor")
        location = request.POST.get("building_location")
        code = request.POST.get("building_code")

        if not name:
            messages.error(request, "Bino nomi kiritilmadi.")
            return render(
                request=request,
                template_name="building/edit.html",
                context={
                    "error": True, 
                    "building": building, 
                    "cityy": City.objects.all(),
                    "next_url": request.GET.get('next', reverse('building')),
                    "next_url_params": request.GET.get('next', '').split('?')[1] if '?' in request.GET.get('next', '') else '',
                },
            )

        if city_pk:
            city = City.objects.filter(pk=city_pk).first()
            building.city = city
        else:
            building.city = None

        building.name = name
        building.location = location
        building.code = code
        building.save()

        messages.success(request, "Bino muvaffaqiyatli tahrirlandi.")
        
        # Redirect to next URL if provided, otherwise to building list
        next_url = get_next_url(request)
        return redirect(next_url)

    cities = City.objects.all()
    next_url = request.GET.get('next', reverse('building'))
    
    # Extract URL parameters for breadcrumb
    next_url_params = ""
    if '?' in next_url:
        next_url_params = "?" + next_url.split('?')[1]

    return render(
        request=request,
        template_name="building/edit.html",
        context={
            "error": False, 
            "building": building, 
            "cityy": cities,
            "next_url": next_url,
            "next_url_params": next_url_params,
        },
    )
    

@user_passes_test
def BuildingDelete(request, id):
    building = get_object_or_404(Building, pk=id)
    
    # Check if building has related homes
    if Home.objects.filter(building=building).exists():
        return JsonResponse({
            "ok": False, 
            "message": "Bu binoga bog'langan uylar mavjud. Avval ularni o'chiring."
        })
        
    building.delete()
    messages.success(request, "Bino muvaffaqiyatli o'chirildi.")
    return JsonResponse({"ok": True})

@user_passes_test
def BuildingPage(request):
    city_id = request.GET.get("city")
    status = request.GET.get("status")
    filters = {}
    if city_id and city_id.isdigit():
        filters["city__id"] = city_id
    if status:
        filters['status'] = True if str(status) == 'true' else False

    if filters:
        buildings = Building.objects.filter(**filters)
    else:
        buildings = Building.objects.all()

    return render(
        request=request,
        template_name="building/building.html",
        context={
            "building": buildings,
            "city_filter": City.objects.all(),
            "active_buildings": Building.objects.filter(status=True).count(),
            "total_homes": Home.objects.all().count(),
            "today_buildings": Building.objects.filter(created__date=datetime.now().date()).count()
        },
    )

@user_passes_test
def BuildingCreate(request):
    if request.method == "POST":
        home_count = request.POST.getlist("home_count")
        name = request.POST.get("building")
        padez_count = request.POST.get("padez_count")
        city_pk = request.POST.get("city_sel")
        floor = request.POST.get("floor")
        location = request.POST.get("building_location")
        code = request.POST.get("building_code")

        if not name:
            messages.error(request, "Bino nomi kiritilmadi.")
            return redirect("building-create")

        if not city_pk:
            messages.error(request, "Shahar tanlanmadi.")
            return redirect("building-create")

        city = City.objects.filter(pk=city_pk).first()
        if city:
            b = Building.objects.create(
                name=name,
                padez=padez_count,
                padez_home=home_count,
                floor=floor,
                city=city,
            )
            b.code = code
            b.location = location
            b.save()
            messages.success(request, "Bino muvaffaqiyatli yaratildi.")
            return redirect("building")
        else:
            messages.error(request, "Tanlangan shahar topilmadi.")

    cities = City.objects.all()
    city_list = []
    for c in cities:
        city_list.append({"id": c.pk, "name": c.name})
    return render(
        request=request,
        template_name="building/create.html",
        context={
            "status": cities.exists(),
            "city": cities,
            "city_list": city_list,
        },
    )

@user_passes_test
def BuildingPage(request):
    # Get filter parameters
    city_id = request.GET.get("city")
    status = request.GET.get("status")
    
    # Build filters dictionary
    filters = {}
    if city_id and city_id.isdigit():
        filters["city__id"] = city_id
    if status:
        filters['status'] = True if str(status) == 'true' else False

    # Apply filters
    if filters:
        buildings = Building.objects.filter(**filters).order_by("-created")
    else:
        buildings = Building.objects.all().order_by("-created")

    # Build filter parameters string for pagination
    filter_params = ""
    param_count = 0
    for param, value in request.GET.items():
        if param != 'page':  # Exclude page parameter
            if param_count == 0:
                filter_params += f"?{param}={value}"
            else:
                filter_params += f"&{param}={value}"
            param_count += 1

    return render(
        request=request,
        template_name="building/building.html",
        context={
            "building": buildings,
            "city_filter": City.objects.all(),
            "active_buildings": Building.objects.filter(status=True).count(),
            "total_homes": Home.objects.all().count(),
            "today_buildings": Building.objects.filter(created__date=datetime.now().date()).count(),
            "filter_params": filter_params,
            "selected_city": int(city_id) if city_id and city_id.isdigit() else None,
            "selected_status": status,
        },
    )

@user_passes_test
def BuildingDelete(request, id):
    building = get_object_or_404(Building, pk=id)
    
    # Check if building has related homes
    if Home.objects.filter(building=building).exists():
        return JsonResponse({
            "ok": False, 
            "message": "Bu binoga bog'langan uylar mavjud. Avval ularni o'chiring."
        })
        
    building.delete()
    messages.success(request, "Bino muvaffaqiyatli o'chirildi.")
    return JsonResponse({"ok": True})

from django.urls import reverse
from urllib.parse import urlencode, unquote

def build_filter_params(request):
    """Build filter parameters from request"""
    filters = {}
    params_dict = {}
    
    building_id = request.GET.get("building")
    city_id = request.GET.get("city")
    status = request.GET.get("status")
    
    if city_id and city_id.isdigit():
        filters["building__city__id"] = city_id
        params_dict["city"] = city_id
        
    if building_id and building_id.isdigit():
        filters["building__id"] = building_id
        params_dict["building"] = building_id
        
    if status:
        filters['home__busy'] = True if status == 'occupied' else False
        params_dict["status"] = status
        
    

    
    return filters, params_dict

def build_filter_url(params_dict):
    """Build filter URL from parameters dictionary"""
    if not params_dict:
        return ""
    
    url_parts = []
    for key, value in params_dict.items():
        url_parts.append(f"{key}={value}")
    
    return "?" + "&".join(url_parts)

def build_next_url(request):
    """Build next URL with current filters"""
    filters, params_dict = build_filter_params(request)
    base_url = reverse('homee')
    if params_dict:
        return f"{base_url}?{urlencode(params_dict)}"
    return base_url

def get_next_url(request):
    """Get the next URL from request parameters"""
    next_url = request.GET.get('next', '')
    if next_url:
        return unquote(next_url)
    return reverse('homee')

@login_required(login_url='login')
def HomePagee(request):
    """Home listing page with filters"""
    filters, params_dict = build_filter_params(request)
    
    if filters:
        homes = Home.objects.filter(**filters)
    else:
        homes = Home.objects.all()

    filter_url = build_filter_url(params_dict)

    return render(
        request=request,
        template_name="home/home.html",
        context={
            "home": homes,
            "city": City.objects.all(),
            "building": Building.objects.all(),
            "params": filter_url,
            "total_homes": Home.objects.count(),
            "available_homes": Home.objects.filter(home__busy=False).count(),
            "occupied_homes": Home.objects.filter(home__busy=True).count(),
            "buildings_count": Building.objects.count(),
            "current_filters": params_dict,  # Current filters for template
        },
    )


@login_required(login_url='login')
def HomeDownload(request):
    filters = {}
    building_id = request.GET.get("building")
    city_id = request.GET.get("city")
    if city_id and city_id.isdigit():
        filters["building__city__id"] = city_id
    if building_id and building_id.isdigit():
        filters["building__id"] = building_id
    
    if filters:
        home = Home.objects.filter(**filters)
    else:
        home = Home.objects.all()

    html_content = """
    <html>
        <head>
            <style>
            .title{
                font-size: 22px;
               text-align: center;
               border-bottom: 1px solid black;
                      font-family: "Times New Roman", Times, serif;
            }
                table {
                    width: 100%;
                    border-collapse: collapse;
                }
                
                th, td {
                    border: 1px solid black;
                    padding: 6px;
                    text-align: center;
                    font-size: 17px;
                    font-family: "Times New Roman", Times, serif;
                }
                td {
                    font-weight: 200;
                }
                th {
                    background-color: #f2f2f2;
                }
                .n{
                    width: 20%
                }
                 .m{
                    width: 40%
                }
                 .i{
                    width: 40%
                }
            </style>
        </head>
        <body>
            <h2 class="title">XONADONLAR MA'LUMOTLARI</h2>
    <table>
                <thead>
                    <tr>
                        <th class="n">N</th>
                        <th class="m">PODEZD</th>
                        <th class="i">QAVAT</th>
                        <th class="i">XONA</th>
                        <th class="i">M<sup>2</sup></th>
                        <th class="i">NARXI</th>
                        <th class="i">HOLATI</th>
                    </tr>
                </thead>
                <tbody>
    """

    for row in home:
        status = "Band" if row.home.busy else "Bo'sh"
        html_content += f"""
                    <tr>
                        <td>{row.home.home_number}</td>
                        <td>{row.home.padez_number}</td>
                        <td>{row.home.home_floor}</td>
                        <td>{row.home.xona}</td>
                        <td>{row.home.field}</td>
                        <td>{row.home.price:,}</td>
                        <td>{status}</td>
                    </tr>
        """

    html_content += """
                </tbody>
            </table>
        </body>
    </html>
    """

    # PDFni yaratish
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="XONADONLAR MA\'LUMOTLARI.pdf"'

    pisa_status = pisa.CreatePDF(BytesIO(html_content.encode("utf-8")), dest=response)
    if pisa_status.err:
        return HttpResponse("PDF yaratishda xatolik yuz berdi", status=500)

    return response

from django.http import FileResponse, Http404
import os
from django.conf import settings

def download_demo(request):
    file_path = os.path.join(settings.MEDIA_ROOT, 'xonadonlar_malumotlari_demo.xlsx')
    if os.path.exists(file_path):
        return FileResponse(open(file_path, 'rb'), as_attachment=True)
    else:
        raise Http404("Fayl topilmadi.")

@user_passes_test
def HomeCreate(request):
    """Create new homes for a building"""
    if request.method == "POST":
        building_pk = request.POST.get("building_sel")
        
        if not building_pk:
            messages.error(request, "Bino tanlanmadi.")
            return redirect("home-create")

        building = get_object_or_404(Building, pk=building_pk)
        padez_counts = building.padez_home
        
        # Har bir padez uchun alohida sikl
        for padez_number, apartment_count in enumerate(padez_counts, start=1):
            # Har bir padez uchun home_number 1 dan boshlanadi
            for home_number in range(1, int(apartment_count) + 1):
                
                # Form ma'lumotlarini olish
                home_mkv = request.POST.get(f"home_maydon_{padez_number}_{home_number}")
                home_mkvp = request.POST.get(f"home_mkv_{padez_number}_{home_number}")
                home_floor = request.POST.get(f"home_floor_{padez_number}_{home_number}")
                home_num = request.POST.get(f"home_num_{padez_number}_{home_number}")
                home_xona = request.POST.get(f"home_xona_{padez_number}_{home_number}")
                floor_plan = request.FILES.get(f"floor_plan_{padez_number}_{home_number}")
                home_cadastral = request.FILES.get(f"home_cadastral_{padez_number}_{home_number}")
                
                # Validate inputs - check if any required field is missing
                if not all([home_mkv, home_floor, home_num, home_xona]):
                    messages.error(request, f"Padez {padez_number}, xonadon {home_number} uchun ma'lumotlar to'liq emas.")
                    continue
                
                try:
                    # Convert values safely with default values if needed
                    try:
                        home_mkv_float = float(home_mkv)
                    except (ValueError, TypeError):
                        messages.error(request, f"Padez {padez_number}, xonadon {home_number} uchun maydon noto'g'ri formatda.")
                        continue
                    
                    try:
                        home_mkvp_int = int(home_mkvp) if home_mkvp else 0
                    except (ValueError, TypeError):
                        messages.error(request, f"Padez {padez_number}, xonadon {home_number} uchun narx noto'g'ri formatda.")
                        continue
                    
                    try:
                        home_floor_int = int(home_floor)
                    except (ValueError, TypeError):
                        messages.error(request, f"Padez {padez_number}, xonadon {home_number} uchun qavat noto'g'ri formatda.")
                        continue
                    
                    try:
                        home_xona_int = int(home_xona)
                    except (ValueError, TypeError):
                        messages.error(request, f"Padez {padez_number}, xonadon {home_number} uchun xonalar soni noto'g'ri formatda.")
                        continue
                    
                    # Create home information
                    hinfo = HomeInformation.objects.create(
                        padez_number=padez_number,
                        home_number=home_num,
                        field=home_mkv_float,
                        price=home_mkvp_int,
                        busy=False,
                        home_floor=home_floor_int,
                        xona=home_xona_int,
                        floor_plan=floor_plan,
                        floor_plan_drawing=home_cadastral
                    )
                    
                    # Create home
                    home = Home.objects.create(building=building, home=hinfo)
                    hinfo.home_model_id = home.pk
                    hinfo.save()
                except Exception as e:
                    messages.error(request, f"Padez {padez_number}, xonadon {home_number} uchun xatolik yuz berdi: {str(e)}")
                    continue
            
        building.status = True
        building.save()
        messages.success(request, "Xonadonlar muvaffaqiyatli yaratildi.")
        return redirect("homee")

    buildings = Building.objects.all()
    cities = []
    for ci in City.objects.all():
        cities.append({"id": ci.pk, "name": ci.name})
    
    js = []
    for building in buildings:
        js.append({
            "id": building.pk,
            "city": building.city.pk if building.city else None,
            "city_name": building.city.name if building.city else "Ma'lumot yo'q",
            "name": building.name,
            "padez": building.padez,
            "padez_home": building.padez_home,
            "floor": building.floor,
            "status": "true" if building.status else "false",
        })
        
    return render(
        request=request,
        template_name="home/create.html",
        context={
            "status": buildings.exists(),
            "city": buildings,
            "js": js,
            "cities": cities,
        },
    )

@user_passes_test
def HomeEdit(request, id):
    """Edit home with filter preservation using next parameter"""
    home_instance = get_object_or_404(Home, pk=id)
    
    if request.method == "POST":
        name = request.POST.get("home")
        maydon = request.POST.get("maydon")
        price = request.POST.get("price")
        # Remove spaces from price for backend processing
        if price:
            price = price.replace(' ', '')
        check = request.POST.get("check")
        floor = request.POST.get("floor")
        honalar = request.POST.get("honalar")
        floor_plan = request.FILES.get("home_plan")
        floor_plan_drawing = request.FILES.get("floor_plan_drawing")
        
        try:
            # Validate inputs
            if not all([name, maydon, price, floor, honalar]):
                messages.error(request, "Barcha ma'lumotlarni to'ldiring.")
                return render(
                    request=request,
                    template_name="home/edit.html",
                    context={
                        "error": True,
                        "building": Building.objects.all(),
                        "home": home_instance,
                        "field": str(home_instance.home.field).replace(",", "."),
                        "next_url": request.GET.get('next', reverse('homee')),
                    },
                )
            
            # Convert comma to dot for float parsing
            number_str = str(maydon).replace(",", ".")
            
            # Update home information
            home_instance.home.home_number = name
            home_instance.home.field = float(number_str)
            home_instance.home.price = int(price)
            home_instance.home.home_floor = int(floor)
            home_instance.home.xona = int(honalar)
            home_instance.home.busy = check == "on"
            hh = home_instance.home
            
            # Update floor plan drawing if provided
            if floor_plan_drawing:
                try:
                    # Delete old image
                    if hh.floor_plan_drawing:
                        storage, path = hh.floor_plan_drawing.storage, hh.floor_plan_drawing.path
                        storage.delete(path)
                except Exception as e:
                    logger.info(f"Eski rasmni o'chirishda xatolik: {e}")
                hh.floor_plan_drawing = floor_plan_drawing
                messages.success(request, "Xonadon kadastri rasmi muvaffaqiyatli yangilandi.")
            
            # Update floor plan if provided
            if floor_plan:
                try:
                    # Delete old image
                    if hh.floor_plan:
                        storage, path = hh.floor_plan.storage, hh.floor_plan.path
                        storage.delete(path)
                except Exception as e:
                    logger.info(f"Eski rasmni o'chirishda xatolik: {e}")
                hh.floor_plan = floor_plan
                messages.success(request, "Xonadon loyihasi rasmi muvaffaqiyatli yangilandi.")
            
            hh.save()
            home_instance.save()
                
            messages.success(request, "Xonadon muvaffaqiyatli tahrirlandi.")
            
            # Redirect to next URL if provided, otherwise to home list
            next_url = get_next_url(request)
            return redirect(next_url)
            
        except ValueError:
            messages.error(request, "Noto'g'ri ma'lumotlar kiritildi.")
        except Exception as e:
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")

    buildings = Building.objects.all()
    next_url = request.GET.get('next', reverse('homee'))
    
    return render(
        request=request,
        template_name="home/edit.html",
        context={
            "error": False,
            "building": buildings,
            "home": home_instance,
            "field": str(home_instance.home.field).replace(",", "."),
            "next_url": next_url,
        },
    )


def clean_phone_number(phone):
    if not phone:
        return None
    digits = re.sub(r"\D", "", str(phone))

    if len(digits) == 9:
        digits = "998" + digits
    
    return digits

def normalize_phone(phon):
    if not phon:
        return None
    # Float ko'rinishida kelsa, butun qismini olish
    if isinstance(phon, float):
        phon = str(int(phon))
    phone = str(phon)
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
    
def get_next_contract_number_for_building(building):
    """
    Berilgan bino uchun keyingi shartnoma raqamini qaytaradi
    Har bir bino uchun alohida 1-dan boshlab sanash
    """
    if not building:
        return 1
    
    # Shu bino uchun eng katta shartnoma raqamini topish
    max_contract = Client.objects.filter(
        home__building=building
    ).aggregate(Max('contract'))['contract__max']
    
    if max_contract is None:
        return 1
    else:
        return max_contract + 1
    
import shutil
import requests
from django.core.files.base import ContentFile
from django.core.files import File
def HomeUpload(request):
    """Upload homes data from Excel file"""
    if request.method == "POST":
        building_id = request.POST.get('building')
        uploaded_file = request.FILES.get('file')
        building = Building.objects.filter(pk=building_id).first()

        if not building:
            messages.error(request, "Tanlangan bino topilmadi.")
            return redirect("home-upload")

        if not uploaded_file:
            messages.error(request, "Iltimos, faylni tanlang.")
            return redirect("home-upload")

        temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp_floor_plans')
        os.makedirs(temp_dir, exist_ok=True)

        successful_count = 0

        try:
            wb = openpyxl.load_workbook(uploaded_file)
            sheet = wb.active

            # Extract embedded images beforehand
            embedded_images = {}
            for image in sheet._images:
                img_col = image.anchor._from.col + 1
                img_row = image.anchor._from.row + 1
                
                try:
                    img_data = image._data()
                    if img_row not in embedded_images:
                        embedded_images[img_row] = {}
                    embedded_images[img_row][img_col] = img_data
                except Exception as e:
                    logger.info(f"Embedded image extract error: {e}")
                    continue

            for row_idx, row in enumerate(sheet.iter_rows(min_row=2, values_only=False), start=2):
                if all(cell.value is None for cell in row):
                    continue

                try:
                    def get_cell_value(idx, default):
                        val = row[idx].value
                        return val if val is not None else default

                    narxi = get_cell_value(0, 0)
                    xona_raqami = get_cell_value(1, 0)
                    podezd = get_cell_value(2, 1)
                    qavat = get_cell_value(3, 1)
                    xonalar_soni = get_cell_value(4, 1)
                    maydoni = get_cell_value(5, 0)

                    try:
                        narxi = int(narxi)
                        xona_raqami = int(xona_raqami)
                        podezd = int(podezd)
                        qavat = int(qavat)
                        xonalar_soni = int(xonalar_soni)
                        maydoni = float(maydoni)
                    except (ValueError, TypeError):
                        messages.warning(request, f"Qator {row_idx}: Ma'lumot formatida xatolik.")
                        continue

                    # Create HomeInformation first
                    home_info = HomeInformation.objects.create(
                        padez_number=podezd,
                        home_number=xona_raqami,
                        home_floor=qavat,
                        xona=xonalar_soni,
                        field=maydoni,
                        price=narxi,
                        busy=False,
                    )

                    # Floor plan image (G column - index 6)
                    floor_plan_saved = False
                    cell = row[6] if len(row) > 6 else None
                    if cell and cell.value:
                        floor_plan_saved = save_image_from_cell(
                            cell, home_info, 'floor_plan', 
                            f"floor_plan_{podezd}_{xona_raqami}.png", 
                            row_idx, messages, request
                        )

                    # If no image in cell, check embedded image
                    if not floor_plan_saved and row_idx in embedded_images and 7 in embedded_images[row_idx]:
                        try:
                            img_data = embedded_images[row_idx][7]
                            img_name = f"floor_plan_{podezd}_{xona_raqami}.png"
                            home_info.floor_plan.save(img_name, ContentFile(img_data), save=True)
                        except Exception as e:
                            messages.warning(request, f"Qator {row_idx}: Embedded floor plan saqlashda xatolik: {e}")

                    # Floor plan drawing (H column - index 7)
                    drawing_saved = False
                    cell = row[7] if len(row) > 7 else None
                    if cell and cell.value:
                        drawing_saved = save_image_from_cell(
                            cell, home_info, 'floor_plan_drawing', 
                            f"floor_drawing_{podezd}_{xona_raqami}.png", 
                            row_idx, messages, request
                        )

                    # If no image in cell, check embedded image
                    if not drawing_saved and row_idx in embedded_images and 8 in embedded_images[row_idx]:
                        try:
                            img_data = embedded_images[row_idx][8]
                            img_name = f"floor_drawing_{podezd}_{xona_raqami}.png"
                            home_info.floor_plan_drawing.save(img_name, ContentFile(img_data), save=True)
                        except Exception as e:
                            messages.warning(request, f"Qator {row_idx}: Embedded drawing saqlashda xatolik: {e}")

                    # Create Home model
                    home = Home.objects.create(building=building, home=home_info)
                    home_info.home_model_id = home.pk
                    home_info.save()

                    successful_count += 1

                except Exception as e:
                    messages.warning(request, f"Qator {row_idx}: Xatolik: {e}")
                    continue

            building.status = True
            building.save()

            # Clean up temp directory
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)

            messages.success(request, f"{successful_count} ta xonadon muvaffaqiyatli qo'shildi.")
            return redirect("homee")

        except Exception as e:
            # If error occurs, delete created data
            Home.objects.filter(building=building).delete()
            building.status = False
            building.save()
            messages.error(request, f"Excel faylni o'qishda xatolik: {e}")
            return redirect("home-upload")

    # GET request
    buildings = Building.objects.all()
    cities = [{"id": ci.pk, "name": ci.name} for ci in City.objects.all()]
    js = [{
        "id": building.pk,
        "city": building.city.pk if building.city else None,
        "city_name": building.city.name if building.city else "Ma'lumot yo'q",
        "name": building.name,
        "padez": building.padez,
        "padez_home": building.padez_home,
        "status": 1 if building.status else 0,
    } for building in buildings]

    return render(request, "home/upload.html", {
        "status": buildings.exists(),
        "city": buildings,
        "js": js,
        "cities": cities,
    })

def save_image_from_cell(cell, home_info, field_name, filename, row_idx, messages, request):
    """
    Cell dan rasm saqlash uchun yordamchi funksiya
    """
    try:
        val = cell.value
        image_data = None
        
        if isinstance(val, str):
            if val.startswith('http'):
                # URL dan rasm yuklab olish
                response = requests.get(val, timeout=30)
                if response.status_code == 200:
                    image_data = response.content
                else:
                    messages.warning(request, f"Qator {row_idx}: URL dan rasm yuklab olinmadi.")
                    return False
            elif os.path.exists(val):
                # Lokal fayl yo'li
                with open(val, 'rb') as f:
                    image_data = f.read()
            else:
                messages.warning(request, f"Qator {row_idx}: Fayl topilmadi: {val}")
                return False
        elif hasattr(cell, 'hyperlink') and cell.hyperlink:
            # Hyperlink orqali
            url = cell.hyperlink.target
            if url.startswith('http'):
                response = requests.get(url, timeout=30)
                if response.status_code == 200:
                    image_data = response.content
                else:
                    messages.warning(request, f"Qator {row_idx}: Hyperlink dan rasm yuklab olinmadi.")
                    return False
        
        if image_data:
            # Field name bo'yicha to'g'ri field ni topamiz
            field = getattr(home_info, field_name)
            field.save(filename, ContentFile(image_data), save=True)
            return True
            
    except Exception as e:
        messages.warning(request, f"Qator {row_idx}: Rasm saqlashda xatolik: {e}")
        return False
    
    return False
@user_passes_test
def HomeDelete(request, id):
    home_instance = get_object_or_404(Home, pk=id)
    
    # Check if home is used in any contracts
    if Client.objects.filter(home=home_instance).exists():
        return JsonResponse({
            "ok": False, 
            "message": "Bu uyga bog'langan shartnomalar mavjud. Avval ularni o'chiring."
        })
    
    # Delete home information first
    home_info = home_instance.home
    home_instance.delete()
    home_info.delete()
    
    messages.success(request, "Uy muvaffaqiyatli o'chirildi.")
    return JsonResponse({"ok": True})

async def send_sms(phone, sms: str):
    if not phone:
        return False
        
    try:
        url = "https://notify.eskiz.uz/api/message/sms/send"
        params = {
            "mobile_phone": f"{phone}",
            "message": f"{sms}",
            "from": "4546",
        }
        headers = {
            "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJleHAiOjE3NTI3NDQwMzQsImlhdCI6MTc1MDE1MjAzNCwicm9sZSI6InVzZXIiLCJzaWduIjoiZGI1NjYwNWVjMTQ2ZjMzNzVjOWYyMDA0N2ZlNzY1M2MxYzlkMzQ4NTZjM2FmODBlZjljYWI3MGE5NDE3YmJkZCIsInN1YiI6IjExMzgxIn0.EeOcYIq0POwawE1SYQ7nhapx5VdFgZqGGsarOFtVUJw",
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, data=params, headers=headers, ssl=False
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info("SMS yuborildi, javob:", data)
                    return True
                else:
                    logger.info(
                        f"SMS yuborishda xatolik:\nstatus: {response.status}\njavob: {await response.text()}"
                    )
                    return False
    except Exception as e:
        logger.info("Xatolik:", e)
        return False

@login_required(login_url='login')
def ClientPage(request):
    clients = ClientInformation.objects.all().order_by("-created")
    search_value = ""
    
    if request.method == "POST":
        action = request.POST.get("action")
        
        if action == "search":
            search_term = request.POST.get("search", "").strip()
            if search_term:
                search_value = search_term
                clients = clients.filter(
                    Q(full_name__icontains=search_term) |
                    Q(phone__icontains=search_term)
                )
        
        elif action == "sms":
            # SMS yuborish funksiyasi
            recipient_type = request.POST.get("recipient_type")
            sms_text = request.POST.get("sms-text")
            custom_recipients = request.POST.get("custom_recipients")
            
            if sms_text:
                phone_numbers = []
                
                if recipient_type == "all":
                    phone_numbers = [client.phone for client in ClientInformation.objects.all()]
                elif recipient_type == "telegram":
                    phone_numbers = [client.phone for client in ClientInformation.objects.filter(heard="Telegramda")]
                elif recipient_type == "instagram":
                    phone_numbers = [client.phone for client in ClientInformation.objects.filter(heard="Instagramda")]
                elif recipient_type == "youtube":
                    phone_numbers = [client.phone for client in ClientInformation.objects.filter(heard="YouTubeda")]
                elif recipient_type == "people":
                    phone_numbers = [client.phone for client in ClientInformation.objects.filter(heard="Odamlar orasida")]
                elif recipient_type == "custom" and custom_recipients:
                    phone_numbers = [phone.strip() for phone in custom_recipients.split(",")]
                
                if phone_numbers:
                    # SMS yuborish logikasi bu yerda bo'ladi
                    # Hozircha faqat success message ko'rsatamiz
                    messages.success(request, f"{len(phone_numbers)} ta mijozga SMS yuborildi.")
                else:
                    messages.error(request, "SMS yuborish uchun telefon raqamlar topilmadi.")
            else:
                messages.error(request, "SMS matni kiritilmadi.")
        
        elif action == "sms-one":
            # Bitta mijozga SMS yuborish
            custom_recipients = request.POST.get("custom_recipients")
            sms_text = request.POST.get("sms-text")
            
            if sms_text and custom_recipients:
                # SMS yuborish logikasi bu yerda bo'ladi
                messages.success(request, f"{custom_recipients} raqamiga SMS yuborildi.")
            else:
                messages.error(request, "SMS matni yoki telefon raqam kiritilmadi.")

    # GET parametrlari orqali filterlash
    filter_param = request.GET.get("filter")
    date_param = request.GET.get("date")
    phone_param = request.GET.get("phone")
    search_param = request.GET.get("search")
    
    if filter_param:
        heard_options = {
            "0": "Telegramda",
            "1": "Instagramda", 
            "2": "YouTubeda",
            "3": "Odamlar orasida",
            "4": "Xech qayerda"
        }
        if filter_param in heard_options:
            clients = clients.filter(heard=heard_options[filter_param])
    
    if date_param:
        try:
            filter_date = datetime.strptime(date_param, "%Y-%m-%d").date()
            clients = clients.filter(created__date=filter_date)
        except ValueError:
            pass
    
    if phone_param:
        clients = clients.filter(phone__icontains=phone_param)
    
    if search_param:
        search_value = search_param
        clients = clients.filter(
            Q(full_name__icontains=search_param) |
            Q(phone__icontains=search_param)
        )

    # Filter parametrlarini saqlash
    filters, params_dict = build_filter_params(request)
    filter_params = build_filter_url(params_dict)
    
    # Statistikalar
    today = timezone.now().date()
    active_clients = clients.filter(created__date__gte=today - timedelta(days=30))
    today_clients = clients.filter(created__date=today).count()

    context = {
        "client": clients,
        "search_value": search_value,
        "active_clients": active_clients,
        "today_clients": today_clients,
        "filter_params": filter_params,
        "selected_filter": filter_param,
        "selected_date": date_param,
        "selected_phone": phone_param,
    }

    return render(request, "client/client.html", context)


@login_required(login_url='login')
def ClientCreate(request):
    if request.user.username == "financeadmin":
        return redirect("login")
        
    if request.method == "POST":
        full_name = request.POST.get("full_name")
        phone = request.POST.get("phone")
        phone2 = request.POST.get("phone2", "")
        heard = request.POST.get("heard")

        if not full_name:
            messages.error(request, "Mijoz ismi kiritilmadi.")
            return render(request=request, template_name="client/create.html")
            
        if not phone:
            messages.error(request, "Telefon raqami kiritilmadi.")
            return render(request=request, template_name="client/create.html")
            
        if not heard:
            messages.error(request, "Qayerda eshitgani kiritilmadi.")
            return render(request=request, template_name="client/create.html")

        # Normalize phone numbers
        phone_clean = normalize_phone(phone)
        phone2_clean = normalize_phone(phone2) if phone2 else None
        
        if not phone_clean:
            messages.error(request, "Telefon raqami noto'g'ri formatda.")
            return render(request=request, template_name="client/create.html")

        # Check if client already exists
        existing_client = ClientInformation.objects.filter(
            Q(phone=phone_clean) | Q(full_name=full_name)
        ).first()
        
        if existing_client:
            messages.warning(request, "Bu mijoz allaqachon mavjud.")
            return render(
                request=request, 
                template_name="client/create.html", 
                context={"existing_client": existing_client}
            )

        # Create new client
        ClientInformation.objects.create(
            full_name=full_name, 
            phone=phone_clean, 
            phone2=phone2_clean,
            heard=heard
        )
        messages.success(request, "Mijoz muvaffaqiyatli yaratildi.")
        return redirect("client")

    return render(request=request, template_name="client/create.html")

@login_required(login_url='login')
def ClientDelete(request, id):
    if request.user.username == "financeadmin":
        return redirect("login")
        
    client_instance = get_object_or_404(ClientInformation, pk=id)
    
    # Check if client has contracts
    if Client.objects.filter(client=client_instance).exists():
        return JsonResponse({
            "ok": False,
            "message": "Mijozni olib tashlash mumkin emas. Sababi bu mijoz nomiga xonadan rasmiylashtirilgan.",
        })
    
    client_instance.delete()
    messages.success(request, "Mijoz muvaffaqiyatli o'chirildi.")
    return JsonResponse({"ok": True, "message": "Mijoz muvaffaqiyatli o'chirildi."})

@login_required(login_url='login')
@user_passes_test
def ClientEdit(request, id):
    client = get_object_or_404(ClientInformation, pk=id)
    
    # Filter parametrlarini saqlash
    filters, params_dict = build_filter_params(request)
    filter_params = build_filter_url(params_dict)
    next_url = request.GET.get('next')
    
    if request.method == "POST":
        full_name = request.POST.get("full_name")
        phone = request.POST.get("phone")
        heard = request.POST.get("heard")
        
        if not full_name:
            messages.error(request, "To'liq ism kiritilmadi.")
        elif not phone:
            messages.error(request, "Telefon raqam kiritilmadi.")
        elif not heard:
            messages.error(request, "Qayerda eshitgani tanlanmadi.")
        else:
            # Telefon raqam formatini tekshirish
            phone_clean = re.sub(r'\D', '', phone)
            if len(phone_clean) < 9:
                messages.error(request, "Telefon raqam noto'g'ri formatda.")
            else:
                # Boshqa mijozda bu telefon raqam mavjudligini tekshirish
                existing_client = ClientInformation.objects.filter(phone=phone).exclude(pk=id).first()
                if existing_client:
                    messages.error(request, "Bu telefon raqam bilan boshqa mijoz mavjud.")
                else:
                    # Mijozni yangilash
                    client.full_name = full_name
                    client.phone = phone
                    client.heard = heard
                    client.save()
                    
                    messages.success(request, "Mijoz ma'lumotlari muvaffaqiyatli yangilandi.")
                    
                    # next parametri bo'yicha qaytish
                    if next_url:
                        return redirect(next_url)
                    else:
                        return redirect('client')
    
    context = {
        "client": client,
        "filter_params": build_filter_url(filter_params),
        "next_url": next_url,
    }
    
    return render(request, "client/edit.html", context)

from decimal import Decimal
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from django.utils import timezone
from main.models import Rasrochka
import math

def recreate_payment_schedule(contract, new_payment_amount=None, new_term=None, new_total_price=None):
    """
    Shartnoma to'lov jadvalini qaytadan yaratish
    Eski sanalarni saqlab qoladi
    """
    # Eski to'lov jadvalini olish (sanalarni saqlab qolish uchun)
    old_payments = list(Rasrochka.objects.filter(client=contract).order_by('month'))
    old_dates = {}
    for payment in old_payments:
        old_dates[payment.month] = payment.date
    
    # Yangi qiymatlarni aniqlash
    payment_amount = new_payment_amount if new_payment_amount is not None else contract.payment
    term = new_term if new_term is not None else contract.term
    total_price = new_total_price if new_total_price is not None else contract.home_price
    
    # Eski to'lov jadvalini o'chirish
    Rasrochka.objects.filter(client=contract).delete()
    
    # Yangi to'lov jadvalini yaratish
    if term == 0 or payment_amount == total_price:
        # To'liq to'lov holati
        Rasrochka.objects.create(
            client=contract,
            amount=payment_amount,
            month=0,
            amount_paid=payment_amount,
            qoldiq=0,
            date=old_dates.get(0, contract.created)
        )
        contract.residual = 0
        contract.debt = False
        contract.status = "Tugallangan"
    else:
        # Boshlang'ich to'lov
        if payment_amount > 0:
            Rasrochka.objects.create(
                client=contract,
                amount=payment_amount,
                month=0,
                amount_paid=payment_amount,
                qoldiq=0,
                date=old_dates.get(0, contract.created)
            )
        
        # Qolgan summa
        remaining_amount = total_price - payment_amount
        
        # Oylik to'lov miqdori (100,000 ga yaxlitlash)
        monthly_payment = math.floor((remaining_amount / term) / 100000) * 100000
        
        # Oylik to'lovlarni yaratish
        remaining = remaining_amount
        for month in range(1, term + 1):
            if month == term:  # Oxirgi oy
                amount = remaining
            else:
                amount = min(monthly_payment, remaining)
            
            # Eski sanani ishlatish yoki yangi sana yaratish
            if month in old_dates:
                payment_date = old_dates[month]
            else:
                # Yangi sana yaratish
                start_date = contract.created.replace(day=contract.pay_date or 15)
                payment_date = start_date + relativedelta(months=month)
                
                # Sanani to'g'rilash
                try:
                    payment_date = payment_date.replace(day=contract.pay_date or 15)
                except ValueError:
                    last_day = (payment_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                    payment_date = payment_date.replace(day=last_day.day)
            
            Rasrochka.objects.create(
                client=contract,
                amount=amount,
                month=month,
                amount_paid=0,
                qoldiq=amount,
                date=payment_date
            )
            
            remaining -= amount
        
        contract.residual = remaining_amount
        contract.debt = True
        contract.oylik_tolov = monthly_payment
    
    # Shartnoma ma'lumotlarini yangilash
    contract.payment = payment_amount
    contract.term = term
    contract.home_price = total_price
    contract.count_month = term
    contract.save()

def calculate_precise_total_price(area, price_per_m2):
    """
    Aniq umumiy narxni hisoblash (yaxlitlash muammosini hal qilish)
    """
    # Decimal ishlatib aniq hisoblash
    area_decimal = Decimal(str(area))
    price_decimal = Decimal(str(price_per_m2))
    total = area_decimal * price_decimal
    
    # 1000 ga yaxlitlash (ming so'mga)
    total_rounded = int(total / 1000) * 1000
    
    return total_rounded

def format_price_for_display(price):
    """
    Narxni ko'rsatish uchun formatlash
    """
    return "{:,}".format(int(price)).replace(",", " ")

def parse_price_from_input(price_str):
    """
    Kiritilgan narxni parse qilish
    """
    if not price_str:
        return 0
    
    # Bo'shliqlarni olib tashlash
    cleaned = str(price_str).replace(" ", "").replace(",", "")
    
    try:
        return int(float(cleaned))
    except (ValueError, TypeError):
        return 0

def validate_contract_data(data, contract_id=None):
    """
    Shartnoma ma'lumotlarini tekshirish
    """
    from main.models import Client
    
    errors = []
    
    # Majburiy maydonlarni tekshirish
    required_fields = {
        'client_name': 'Mijoz ismi',
        'client_phone': 'Telefon raqami', 
        'client_passport': 'Passport ma\'lumotlari',
        'muddat': 'Passport berilgan sana',
        'location': 'Yashash manzili',
        'status': 'Shartnoma holati',
        'contract_number': 'Shartnoma raqami'
    }
    
    # for field, field_name in required_fields.items():
    #     if not data.get(field) or str(data.get(field)).strip() == '':
    #         errors.append(f"{field_name} to'ldirilishi shart")
    
    # Shartnoma raqami noyobligini tekshirish
    contract_number = data.get('contract_number')
    if contract_number:
        contract_number = str(contract_number).strip()
        existing_contract = Client.objects.filter(contract=contract_number)
        if contract_id:
            existing_contract = existing_contract.exclude(id=contract_id)
        
        if existing_contract.exists():
            errors.append("Bu shartnoma raqami allaqachon mavjud")
    
    # Raqamli maydonlarni tekshirish - faqat "Rasmiylashtirilmoqda" holati uchun
    if data.get('status') == 'Rasmiylashtirilmoqda':
        # To'lov muddati
        client_payment = data.get('client_payment')
        if not client_payment or str(client_payment).strip() == '':
            errors.append("To'lov muddati to'ldirilishi shart")
        else:
            try:
                client_payment_int = int(client_payment)
                if client_payment_int < 0 or client_payment_int > 120:
                    errors.append("To'lov muddati 0 dan 120 gacha bo'lishi kerak")
            except (ValueError, TypeError):
                errors.append("To'lov muddati raqam bo'lishi kerak")
        
        # To'lov sanasi
        pay_date = data.get('pay_date')
        if not pay_date or str(pay_date).strip() == '':
            errors.append("To'lov sanasi to'ldirilishi shart")
        else:
            try:
                pay_date_int = int(pay_date)
                if pay_date_int < 1 or pay_date_int > 30:
                    errors.append("To'lov sanasi 1 dan 30 gacha bo'lishi kerak")
            except (ValueError, TypeError):
                errors.append("To'lov sanasi raqam bo'lishi kerak")
        
        # Oldindan to'lov
        client_adp = data.get('client_adp')
        if not client_adp or str(client_adp).strip() == '':
            errors.append("Oldindan to'lov miqdori to'ldirilishi shart")
        else:
            try:
                client_adp_amount = parse_price_from_input(client_adp)
                if client_adp_amount < 0:
                    errors.append("Oldindan to'lov manfiy bo'lishi mumkin emas")
            except (ValueError, TypeError):
                errors.append("Oldindan to'lov raqam bo'lishi kerak")
    
    return errors

def recreate_payment_schedule_with_area(contract, new_payment_amount=None, new_term=None, new_total_price=None):
    """
    YANGI: Shartnoma to'lov jadvalini maydon asosida qaytadan yaratish
    """
    # Eski to'lov jadvalini olish (sanalarni saqlab qolish uchun)
    old_payments = list(Rasrochka.objects.filter(client=contract).order_by('month'))
    old_dates = {}
    for payment in old_payments:
        old_dates[payment.month] = payment.date
    
    # Yangi qiymatlarni aniqlash
    payment_amount = new_payment_amount if new_payment_amount is not None else contract.payment
    term = new_term if new_term is not None else contract.term
    total_price = new_total_price if new_total_price is not None else contract.home_price
    
    logger.info(f"Recreating schedule - payment: {payment_amount}, term: {term}, total: {total_price}")
    
    # Eski to'lov jadvalini o'chirish
    Rasrochka.objects.filter(client=contract).delete()
    
    # Yangi to'lov jadvalini yaratish
    if term == 0 or payment_amount == total_price:
        # To'liq to'lov holati
        Rasrochka.objects.create(
            client=contract,
            amount=payment_amount,
            month=0,
            amount_paid=payment_amount,
            qoldiq=0,
            date=old_dates.get(0, contract.created)
        )
        contract.residual = 0
        contract.debt = False
        contract.status = "Tugallangan"
    else:
        # Boshlang'ich to'lov
        if payment_amount > 0:
            Rasrochka.objects.create(
                client=contract,
                amount=payment_amount,
                month=0,
                amount_paid=payment_amount,
                qoldiq=0,
                date=old_dates.get(0, contract.created)
            )
        
        # Qolgan summa
        remaining_amount = total_price - payment_amount
        
        # YANGI: Maydon asosida oylik to'lov miqdori
        if contract.home and contract.home.home and contract.home.home.field > 0:
            monthly_payment = PriceCalculator.calculate_monthly_payment_by_area(
                total_price, payment_amount, contract.home.home.field, term
            )
        else:
            # Fallback to old method if no area available
            monthly_payment = math.floor((remaining_amount / term) / 100000) * 100000
        
        logger.info(f"New monthly payment calculated: {monthly_payment}")
        
        # Oylik to'lovlarni yaratish
        remaining = remaining_amount
        for month in range(1, term + 1):
            if month == term:  # Oxirgi oy
                amount = remaining
            else:
                amount = min(monthly_payment, remaining)
            
            # Eski sanani ishlatish yoki yangi sana yaratish
            if month in old_dates:
                payment_date = old_dates[month]
            else:
                # Yangi sana yaratish
                start_date = contract.created.replace(day=contract.pay_date or 15)
                payment_date = start_date + relativedelta(months=month)
                
                # Sanani to'g'rilash
                try:
                    payment_date = payment_date.replace(day=contract.pay_date or 15)
                except ValueError:
                    last_day = (payment_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                    payment_date = payment_date.replace(day=last_day.day)
            
            Rasrochka.objects.create(
                client=contract,
                amount=amount,
                month=month,
                amount_paid=0,
                qoldiq=amount,
                date=payment_date
            )
            
            remaining -= amount
        
        contract.residual = remaining_amount
        contract.debt = True
        contract.oylik_tolov = monthly_payment
    
    # Shartnoma ma'lumotlarini yangilash
    contract.payment = payment_amount
    contract.term = term
    contract.home_price = total_price
    contract.count_month = term
    contract.save()


def update_contract_from_form_data(contract, form_data):
    """
    YANGILANGAN: Enhanced contract update with proper status handling and building-specific contract numbers
    """
    from main.models import Home, ClientInformation, Rasrochka
    
    logger.info(f"Updating contract {contract.id} with status: {form_data.get('status')}")
    
    old_status = contract.status
    new_status = form_data.get('status', contract.status)
    
    # Always update client information (allowed for all statuses)
    client = contract.client
    client.full_name = form_data.get('client_name', client.full_name)
    client.phone = normalize_phone(form_data.get('client_phone', client.phone))
    client.phone2 = normalize_phone(form_data.get('client_phone2', client.phone2))
    client.heard = form_data.get('heard', client.heard)
    client.save()
    
    # Update basic contract info
    old_contract_number = contract.contract
    new_contract_number = form_data.get('contract_number')
    
    # YANGI: Shartnoma raqamini tekshirish va yangilash
    if new_contract_number and int(new_contract_number) != old_contract_number:
        # Yangi shartnoma raqami shu bino uchun mavjudligini tekshirish
        existing_contract = Client.objects.filter(
            home__building=contract.home.building,
            contract=int(new_contract_number)
        ).exclude(id=contract.id).first()
        
        if existing_contract:
            logger.warning(f"Contract number {new_contract_number} already exists for building {contract.home.building.name}")
            # Xatolik qaytarish o'rniga, eski raqamni saqlab qolish
            contract.contract = old_contract_number
        else:
            contract.contract = int(new_contract_number)
            logger.info(f"Contract number updated from {old_contract_number} to {new_contract_number}")
    
    contract.passport = form_data.get('client_passport', contract.passport)
    contract.passport_muddat = form_data.get('muddat', contract.passport_muddat)
    contract.location = form_data.get('location', contract.location)
    contract.location2 = form_data.get('location2', contract.location2)
    contract.status = new_status
    
    logger.info(f"Status changed from {old_status} to {new_status}")
    
    # Handle status-specific updates
    if new_status == "Rasmiylashtirilmoqda":
        # Full editing allowed - update all fields
        logger.info("Status is 'Rasmiylashtirilmoqda' - updating all fields")
        
        # YANGI: Narx hisoblash mantigi
        total_price_input = form_data.get('total_price_plain') or form_data.get('total_price')
        kvm_price_input = form_data.get('kvm_plain') or form_data.get('kvm')
        
        logger.info(f"Edit - Total price input: {total_price_input}")
        logger.info(f"Edit - KVM price input: {kvm_price_input}")
        
        if total_price_input:
            # Agar umumiy summa kiritilgan bo'lsa, uni asosiy summa sifatida ishlatish
            total_price = float(str(total_price_input).replace(' ', ''))
            
            # M² narxini umumiy summadan hisoblash
            if contract.home and contract.home.home and contract.home.home.field > 0:
                kvm_price = total_price / contract.home.home.field
                contract.home.home.price = kvm_price
                contract.home.home.save()
                logger.info(f"Updated m2 price from total: {kvm_price}")
            
            contract.home_price = total_price
            logger.info(f"Using total price as base: {total_price}")
            
        elif kvm_price_input:
            # Agar faqat m² narxi kiritilgan bo'lsa, umumiy summani hisoblash
            kvm_price = float(str(kvm_price_input).replace(' ', ''))
            if contract.home and contract.home.home:
                contract.home.home.price = kvm_price
                contract.home.home.save()
                total_price = PriceCalculator.calculate_total_price(
                    contract.home.home.field, kvm_price
                )
                contract.home_price = total_price
                logger.info(f"Calculated total from m2 price: {total_price}")
        else:
            # Mavjud narxlarni saqlab qolish
            total_price = get_contract_total_price(contract)
            logger.info(f"Using existing total price: {total_price}")
        
        # Update payment information
        new_payment = PriceCalculator.parse_price_input(
            form_data.get('client_adp_plain', form_data.get('client_adp', contract.payment))
        )
        new_term = int(form_data.get('client_payment', contract.term) or 0)
        new_pay_date = int(form_data.get('pay_date', contract.pay_date) or 15)
        
        logger.info(f"Payment data - payment: {new_payment}, term: {new_term}, total: {total_price}")
        
        # Check if payment schedule needs recreation
        payment_changed = (
            new_payment != contract.payment or 
            new_term != contract.term or 
            total_price != contract.home_price
        )
        
        if payment_changed:
            logger.info("Payment data changed - recreating payment schedule with new method")
            contract.pay_date = new_pay_date
            
            # YANGI: Maydon asosida to'lov jadvalini qayta yaratish
            recreate_payment_schedule_with_area(contract, new_payment, new_term, total_price)
        else:
            contract.pay_date = new_pay_date
            contract.save()
            
    elif new_status == "Tugallangan":
        # Complete all payments
        if old_status != "Tugallangan":
            logger.info("Completing all payments for finished contract")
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
            logger.info("Cancelling contract and freeing home")
            if contract.home and contract.home.home:
                contract.home.home.busy = False
                contract.home.home.save()
            
            contract.residual = 0
            contract.debt = False
    
    # Save contract
    contract.save()
    return contract




@login_required(login_url='login')
def ContractPage(request):
    qarzdorlik = 0
    for i in Client.objects.all():
        qarzdorlik += i.residual
    if request.user.username == "financeadmin":
        return redirect("login")

    # Handle payment POST request
    if request.method == "POST":
        payment_type = request.POST.get("payment-type")
        
        if payment_type == "custom":
            contract_id = request.POST.get("contract-id")
            custom_amount = request.POST.get("customAmount")
            if custom_amount:
                custom_amount = custom_amount.replace(' ', '')
            
            if not contract_id or not custom_amount:
                messages.warning(request, "To'lov ma'lumotlari to'liq emas")
            else:
                try:
                    contract = Client.objects.get(pk=contract_id)
                    custom_amount = int(custom_amount)
                    
                    # Process the payment directly here
                    rasrochka_entries = Rasrochka.objects.filter(
                        client=contract, 
                        qoldiq__gt=0
                    ).order_by('month')
                    
                    if rasrochka_entries.exists():
                        remaining_amount = custom_amount
                        
                        for entry in rasrochka_entries:
                            if remaining_amount <= 0:
                                break
                                
                            # Calculate how much we can pay for this month
                            payment_for_this_month = min(remaining_amount, entry.qoldiq)
                            
                            # Update the payment record
                            entry.amount_paid += payment_for_this_month
                            entry.pay_date = timezone.now()
                            entry.save()
                            
                            # Reduce the remaining amount
                            remaining_amount -= payment_for_this_month
                    
                        contract.residual -= int(custom_amount)
                        contract.save()
                        
                        messages.success(request, f"{"{:,}".format(custom_amount).replace(",", " ")} so'm miqdorida to'lov muvaffaqiyatli amalga oshirildi")
                    else:
                        messages.warning(request, "Barcha to'lovlar to'langan")
                except Client.DoesNotExist:
                    messages.warning(request, "Shartnoma topilmadi")
                except ValueError:
                    messages.warning(request, "To'lov miqdori noto'g'ri formatda")

    # Build filters and get contracts
    filters, params_dict = build_contract_filter_params(request)
    
    # Apply search filter separately
    q = request.GET.get("q")
    if q:
        contract_queryset = Client.objects.filter(
            Q(passport__icontains=q) | 
            Q(client__full_name__icontains=q) |
            Q(client__phone__icontains=q) |
            Q(client__phone2__icontains=q) |
            Q(contract__icontains=q),
        )
    elif filters:
        contract_queryset = Client.objects.filter(**filters)
    else:
        contract_queryset = Client.objects.all()

    # Get all contracts with payment information
    contracts_with_payments = []
    for c in contract_queryset.order_by("-created"):
        # Get all Rasrochka entries for this contract
        rasrochka_entries = Rasrochka.objects.filter(client=c).order_by("date")
        
        # Calculate payment information
        total_amount = rasrochka_entries.aggregate(Sum('amount'))['amount__sum'] or 0
        total_paid = rasrochka_entries.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        total_remaining = rasrochka_entries.aggregate(Sum('qoldiq'))['qoldiq__sum'] or 0
        
        # Get initial payment (month 0)
        initial_payment = rasrochka_entries.filter(month=0).first()
        initial_payment_amount = initial_payment.amount if initial_payment else 0
        
        # Get monthly payment (first regular month)
        monthly_payment = rasrochka_entries.filter(month__gt=0).first()
        monthly_payment_amount = monthly_payment.amount if monthly_payment else 0
        
        # Get next unpaid month
        next_unpaid = rasrochka_entries.filter(qoldiq__gt=0).order_by('month').first()
        next_unpaid_month = next_unpaid.month if next_unpaid else None
        next_unpaid_amount = next_unpaid.qoldiq if next_unpaid else 0
        
        # Count remaining months to pay
        remaining_months = rasrochka_entries.filter(qoldiq__gt=0).count()
        
        # Check if contract is in debt (has any remaining balance)
        is_in_debt = total_remaining > 0
        
        # Add payment information to contract
        c.payment_info = {
            'initial_payment': initial_payment_amount,
            'total_amount': total_amount,
            'total_paid': total_paid,
            'total_remaining': total_remaining,
            'monthly_payment': monthly_payment_amount,
            'next_unpaid_month': next_unpaid_month,
            'next_unpaid_amount': next_unpaid_amount,
            'remaining_months': remaining_months,
            'is_in_debt': is_in_debt,
            "active_contracts": Client.objects.filter(debt=True).count(),
            'total_debt': int(qarzdorlik),
            'debtors_count': Client.objects.filter(debt=True).count()
        }
        
        contracts_with_payments.append(c)

    # Build filter URL for pagination and navigation
    filter_url = build_contract_filter_url(params_dict)

    # Prepare filter options
    city_l = [{"name": "Barchasi", "url": "?"}] + [
        {"name": city.name, "url": f"?city={city.pk}"}
        for city in City.objects.all()
    ]

    building_l = [{"name": "Barchasi", "url": "?"}] + [
        {
            "name": f"{building.city.name} -> {building.name}" if building.city else f"Unknown -> {building.name}",
            "url": f"?building={building.pk}",
        }
        for building in Building.objects.all()
    ]

    home_filter = []
    index = 0
    
    for x in City.objects.all():
        home_filter.append(
            {"name": x.name, "url": f"?city={x.pk}", "building": []}
        )
        building = Building.objects.filter(city=x)
        if building.exists():
            for l in building:
                home_filter[index]["building"].append(
                    {"name": l.name, "url": f"?building={l.pk}"}
                )
        else:
            home_filter[index]["building"].append(
                {"name": "Binolar yo'q", "url": "", "content": "disabled"}
            )
        index += 1

    return render(
        request=request,
        template_name="contract/contract.html",
        context={
            "contract": contracts_with_payments,
            "city_filter": city_l,
            "building_filter": building_l,
            "home_filter": home_filter,
            "cities": City.objects.all(),
            "buildings": Building.objects.all(),
            "active_contracts": Client.objects.filter(debt=True).count(),
            'total_debt': int(qarzdorlik),
            'debtors_count': Client.objects.filter(debt=True).count(),
            'filter_params': filter_url,
            'search_value': q or '',
            'selected_city': int(params_dict.get('city', 0)) if params_dict.get('city') else None,
            'selected_building': int(params_dict.get('building', 0)) if params_dict.get('building') else None,
            'selected_debt': params_dict.get('debt'),
            'selected_status': params_dict.get('status'),
        },
    )


@login_required(login_url='login')
def ContractCreate(request):
    """
    YANGILANGAN: Shartnoma yaratish funksiyasi
    Har bir bino uchun alohida shartnoma raqami (1-dan boshlab)
    """
    if request.user.username == "financeadmin":
        return redirect("login")
        
    if request.method == "POST":
        logger.info("=== CONTRACT CREATE DEBUG ===")
        logger.info("POST data:", dict(request.POST))
        
        # Extract form data
        city_sel = request.POST.get("city_sel")
        building_sel = request.POST.get("building_sel")
        padez_sel = request.POST.get("selected_padez")
        selected_home = request.POST.get("selected_home")
        client_name = request.POST.get("client_name")
        client_phone = request.POST.get("client_phone")
        client_phone2 = request.POST.get("client_phone2")
        client_passport = request.POST.get("client_passport")
        muddat = request.POST.get("muddat")
        olingan = request.POST.get("olingan")
        location = request.POST.get("location")
        location2 = request.POST.get("location2")
        client_payment = request.POST.get("client_payment")
        client_adp = request.POST.get("client_adp")
        status = request.POST.get("status")
        pay_date = request.POST.get("pay_date")
        heard = request.POST.get("heard")

        # YANGI: Umumiy summa va m² narxini olish
        total_price_input = request.POST.get("total_price_plain") or request.POST.get("total_price")
        kvm_price_input = request.POST.get("kvm_plain") or request.POST.get("kvm")
        
        logger.info(f"Total price input: {total_price_input}")
        logger.info(f"KVM price input: {kvm_price_input}")

        # Validate numeric fields
        try:
            client_phone = normalize_phone(client_phone)
            client_phone2 = normalize_phone(client_phone2) if client_phone2 else None
            client_payment = int(client_payment or 0)
            client_adp = PriceCalculator.parse_price_input(client_adp)
            pay_date = int(pay_date or 15)  # Default to 15th if not provided
        except ValueError as e:
            messages.error(
                request,
                "Telefon raqami, to'lov muddati, avans to'lovi va to'lov sanasi raqam bo'lishi kerak.",
            )
            return redirect("contract-create")

        # Find the selected home
        homee = Home.objects.filter(
            building=building_sel,
            home__padez_number=padez_sel,
            home__home_number=selected_home,
        )
        
        if not homee.exists():
            messages.error(request, "Tanlangan uy topilmadi.")
            return redirect("contract-create")
                
        home = homee.first()
        
        # Check if home is already busy
        if home.home.busy:
            messages.error(request, "Bu uy allaqachon band.")
            return redirect("contract-create")
        
        # YANGI: Bino uchun keyingi shartnoma raqamini olish
        contract_number = get_next_contract_number_for_building(home.building)
        logger.info(f"Next contract number for building {home.building.name}: {contract_number}")
        
        # YANGI: Narx hisoblash mantigi
        if total_price_input:
            # Agar umumiy summa kiritilgan bo'lsa, uni asosiy summa sifatida ishlatish
            total_price = PriceCalculator.parse_price_input(total_price_input)
            
            # M² narxini umumiy summadan hisoblash
            if home.home.field > 0:
                kvm_price = total_price / home.home.field
            else:
                kvm_price = PriceCalculator.parse_price_input(kvm_price_input) if kvm_price_input else home.home.price
            
            logger.info(f"Using total price as base: {total_price}")
            logger.info(f"Calculated m2 price: {kvm_price}")
            
        elif kvm_price_input:
            # Agar faqat m² narxi kiritilgan bo'lsa, umumiy summani hisoblash
            kvm_price = PriceCalculator.parse_price_input(kvm_price_input)
            total_price = PriceCalculator.calculate_total_price(home.home.field, kvm_price)
            
            logger.info(f"Using m2 price: {kvm_price}")
            logger.info(f"Calculated total price: {total_price}")
            
        else:
            # Agar hech narsa kiritilmagan bo'lsa, mavjud narxlarni ishlatish
            kvm_price = home.home.price
            total_price = PriceCalculator.calculate_total_price(home.home.field, kvm_price)
            
            logger.info(f"Using existing prices - m2: {kvm_price}, total: {total_price}")
            
        # Update home price if it has changed
        if kvm_price != home.home.price:
            home.home.price = kvm_price
            home.home.save()
            logger.info(f"Updated home price to: {kvm_price}")
                
        # Find or create client
        mijoz = ClientInformation.objects.filter(
            Q(full_name=client_name) & Q(phone=client_phone)
        ).first()
        
        if mijoz:
            # Update existing client
            mijoz.full_name = client_name
            mijoz.phone = client_phone
            mijoz.phone2 = client_phone2
            if heard:
                mijoz.heard = heard
            mijoz.save()
        else:
            # Create new client
            mijoz = ClientInformation.objects.create(
                full_name=client_name, 
                phone=client_phone,
                phone2=client_phone2,
                heard=heard or "Xech qayerda"
            )
        
        # Validate payment data
        payment_errors = PriceCalculator.validate_payment_data(total_price, client_adp, client_payment)
        if payment_errors:
            for error in payment_errors:
                messages.error(request, error)
            return redirect("contract-create")
        
        # Process payment terms
        if client_payment != 0:
            if client_adp != 0:
                # Full payment case
                if client_adp >= total_price:
                    contract = Client.objects.create(
                        client=mijoz,
                        contract=contract_number,
                        home=home,
                        passport=client_passport,
                        passport_muddat=muddat,
                        given=olingan,
                        location=location,
                        location2=location2,
                        term=0,
                        payment=client_adp,
                        residual=0,
                        oylik_tolov=0,
                        count_month=0,
                        residu=0,
                        status="Tugallangan",
                        debt=False,
                        pay_date=pay_date,
                        home_price=total_price,
                        created=timezone.now(),
                    )
                    Rasrochka.objects.create(
                        client=contract, 
                        amount=client_adp, 
                        month=0, 
                        amount_paid=client_adp, 
                        qoldiq=0, 
                        date=timezone.now()
                    )
                else:
                    # Installment payment case - YANGI HISOBLASH
                    remaining_amount = PriceCalculator.calculate_remaining_balance(total_price, client_adp)
                    
                    # YANGI: Maydon asosida oylik to'lov hisoblash
                    monthly_payment = PriceCalculator.calculate_monthly_payment_by_area(
                        total_price, client_adp, home.home.field, client_payment
                    )
                    
                    logger.info(f"New calculation method:")
                    logger.info(f"Total price: {total_price}")
                    logger.info(f"Initial payment: {client_adp}")
                    logger.info(f"Remaining: {remaining_amount}")
                    logger.info(f"Area: {home.home.field}")
                    logger.info(f"Months: {client_payment}")
                    logger.info(f"Monthly payment: {monthly_payment}")

                    contract = Client.objects.create(
                        client=mijoz,
                        contract=contract_number,
                        home=home,
                        passport=client_passport,
                        passport_muddat=muddat,
                        given=olingan,
                        location=location,
                        location2=location2,
                        term=client_payment,
                        payment=client_adp,
                        residual=remaining_amount,
                        oylik_tolov=monthly_payment,
                        count_month=client_payment,
                        residu=0,
                        status=status,
                        debt=True,
                        pay_date=pay_date,
                        home_price=total_price,
                        created=timezone.now(),
                    )
                    
                    # Create initial payment record
                    Rasrochka.objects.create(
                        client=contract,
                        amount=client_adp,
                        month=0, 
                        amount_paid=client_adp,
                        qoldiq=0,
                        date=timezone.now()
                    )
                    
                    # Set the start date for installments
                    start_date = timezone.now().replace(day=pay_date)
                    if start_date.day < timezone.now().day:
                        start_date += timedelta(days=32)
                    start_date = start_date.replace(day=pay_date)

                    # Create monthly payment records
                    remaining = remaining_amount
                    for month in range(1, client_payment + 1):
                        if month == client_payment:  # Last payment
                            amount = remaining
                        else:
                            amount = min(monthly_payment, remaining)
                        
                        # Calculate the next month date
                        next_month_date = start_date + relativedelta(months=+month)

                        # Get the last day of that month
                        last_day_of_month = (next_month_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                        # Use the minimum of pay_date and the last day of the month
                        actual_pay_date = min(pay_date, last_day_of_month.day)
                        payment_date = next_month_date.replace(day=actual_pay_date)
                        
                        Rasrochka.objects.create(
                            client=contract,
                            amount=amount,
                            month=month, 
                            amount_paid=0,
                            qoldiq=amount,
                            date=payment_date
                        )
                        
                        remaining -= amount
            else:
                # No initial payment case - YANGI HISOBLASH
                remaining_amount = total_price
                
                # YANGI: Maydon asosida oylik to'lov hisoblash
                monthly_payment = PriceCalculator.calculate_monthly_payment_by_area(
                    total_price, 0, home.home.field, client_payment
                )
                
                logger.info(f"No initial payment - monthly: {monthly_payment}")
                
                contract = Client.objects.create(
                    client=mijoz,
                    contract=contract_number,
                    home=home,
                    passport=client_passport,
                    passport_muddat=muddat,
                    given=olingan,
                    location=location,
                    location2=location2,
                    term=client_payment,
                    payment=0,
                    residual=remaining_amount,
                    oylik_tolov=monthly_payment,
                    count_month=client_payment,
                    residu=0,
                    status=status,
                    debt=True,
                    pay_date=pay_date,
                    home_price=total_price,
                    created=timezone.now(),
                )
                
                # Set the start date for installments
                start_date = timezone.now().replace(day=pay_date)
                if start_date.day < timezone.now().day:
                    start_date += timedelta(days=32)
                start_date = start_date.replace(day=pay_date)

                # Create monthly payment records
                remaining = remaining_amount
                for month in range(1, client_payment + 1):
                    if month == client_payment:  # Last payment
                        amount = remaining
                    else:
                        amount = min(monthly_payment, remaining)
                    
                    # Calculate the next month date
                    next_month_date = start_date + relativedelta(months=+month)

                    # Get the last day of that month
                    last_day_of_month = (next_month_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                    # Use the minimum of pay_date and the last day of the month
                    actual_pay_date = min(pay_date, last_day_of_month.day)
                    payment_date = next_month_date.replace(day=actual_pay_date)
                    
                    Rasrochka.objects.create(
                        client=contract,
                        amount=amount,
                        month=month, 
                        amount_paid=0,
                        qoldiq=amount,
                        date=payment_date
                    )
                    
                    remaining -= amount
            
            # Mark home as busy (sold)
            home.home.busy = True
            home.home.save()
        else:
            # Zero payment term case (full payment)
            if client_adp >= total_price:
                contract = Client.objects.create(
                    client=mijoz,
                    contract=contract_number,
                    home=home,
                    passport=client_passport,
                    passport_muddat=muddat,
                    given=olingan,
                    location=location,
                    location2=location2,
                    term=0,
                    payment=client_adp,
                    residual=0,
                    oylik_tolov=0,
                    count_month=0,
                    residu=0,
                    status="Tugallangan",
                    debt=False,
                    pay_date=pay_date,
                    home_price=total_price,
                    created=timezone.now(),
                )
                Rasrochka.objects.create(
                    client=contract,
                    amount=client_adp,
                    month=0, 
                    amount_paid=client_adp,
                    qoldiq=0,
                    date=timezone.now()
                )
                home.home.busy = True
                home.home.save()
            else:
                messages.error(request, "To'lov muddati 0 bo'lsa, to'liq to'lov qilinishi kerak.")
                return redirect("contract-create")
        
        # Final status check
        if contract.residual <= 0:
            contract.debt = False
            contract.status = "Tugallangan"
            contract.save()
        
        # SMS yuborish
        # try:
        #     asyncio.run(send_sms(
        #         phone=contract.client.phone, 
        #         sms=f"Hurmatli {contract.client.full_name}. #{contract.contract} raqamli shartnoma bo'yicha qilgan to'lovingiz qabul qilindi. To'lov miqdori: {PriceCalculator.format_price_display(total_price)} so'm. Shartnoma bo'yicha qolgan to'lov miqdori: {int(contract.residual)} so'm. Mega Building MCHJ."
        #     ))
        # except Exception as e:
        #     logger.info(f"SMS yuborishda xatolik: {e}")
        
        messages.success(request, f"Shartnoma muvaffaqiyatli yaratildi. Bino: {home.building.name}, Shartnoma raqami: {contract_number}, Umumiy narx: {PriceCalculator.format_price_display(total_price)} so'm")
        return redirect("contract")

    # GET request handling
    city = City.objects.all()
    building = Building.objects.all()
    home = Home.objects.all()

    data = {"city": [], "building": [], "home": []}

    for i in city:
        data["city"].append({
            "id": i.pk, 
            "name": i.name
        })
        
    for x in building:
        data["building"].append({
            "id": x.pk,
            "name": x.name,
            "city": x.city.pk if x.city else None,
            "padez": x.padez,
            "padez_home": x.padez_home,
            "floor": x.floor,
            "status": "true" if x.status else "false",
        })

    for y in home:
        home_c = Client.objects.filter(home__home=y.home).first()
        # Umumiy narxni to'g'ri hisoblash
        total_price = PriceCalculator.calculate_total_price(y.home.field, y.home.price)
        
        if home_c:
            data["home"].append({
                "id": y.pk,
                "building": y.building.pk,
                "home": y.home.pk,
                "padez_number": y.home.padez_number,
                "home_number": y.home.home_number,
                "home_floor": y.home.home_floor,
                "field": y.home.field,
                "price": y.home.price,
                "total_price": float(total_price),  # To'g'ri hisoblangan umumiy narx
                "rooms": y.home.xona,
                "busy": "true" if y.home.busy else "false",
                "home_model_id": y.home.home_model_id or "",
                "floor_plan": y.home.floor_plan.url if y.home.floor_plan else '',
                "floor_plan_drawing": y.home.floor_plan_drawing.url if y.home.floor_plan_drawing else '',
                "contract_status":  home_c.status or "",
            })
        else:
            data["home"].append({
                "id": y.pk,
                "building": y.building.pk,
                "home": y.home.pk,
                "padez_number": y.home.padez_number,
                "home_number": y.home.home_number,
                "home_floor": y.home.home_floor,
                "field": y.home.field,
                "price": y.home.price,
                "total_price": float(total_price),  # To'g'ri hisoblangan umumiy narx
                "rooms": y.home.xona,
                "busy": "true" if y.home.busy else "false",
                "home_model_id": y.home.home_model_id or "",
                "floor_plan": y.home.floor_plan.url if y.home.floor_plan else '',
                "floor_plan_drawing": y.home.floor_plan_drawing.url if y.home.floor_plan_drawing else '',
            })

    return render(
        request=request,
        template_name="contract/create.html",
        context={
            "city": city,
            "building": building,
            "home": home,
            "result": data,
        },
    )


from django.views.decorators.csrf import csrf_exempt
@login_required
@csrf_exempt
def ContractEdit(request, id):
    contract = get_object_or_404(Client, pk=id)
    
    # Get next URL for redirect with filters
    next_url = get_contract_next_url(request)
    filters, params_dict = build_contract_filter_params(request)
    filter_params = build_contract_filter_url(params_dict)
    
    if request.method == "POST":
        try:
            with transaction.atomic():
                # Get form data
                client_name = request.POST.get("client_name", "").strip()
                client_phone = request.POST.get("client_phone", "").strip()
                client_phone2 = request.POST.get("client_phone2", "").strip()
                client_passport = request.POST.get("client_passport", "").strip()
                muddat = request.POST.get("muddat", "").strip()
                location = request.POST.get("location", "").strip()
                heard = request.POST.get("heard", "").strip()
                contract_number = request.POST.get("contract_number", "").strip()
                
                # Payment data
                client_payment = request.POST.get("client_payment", "0")
                pay_date = request.POST.get("pay_date", "15")
                client_adp = request.POST.get("client_adp", "0")
                status = request.POST.get("status", "Rasmiylashtirilmoqda")
                
                # Home selection data
                selected_seat = request.POST.get("selected_seat", "")
                city_sel = request.POST.get("city_sel", "")
                building_sel = request.POST.get("building_sel", "")
                
                # Price data - use plain values if available
                kvm_plain = request.POST.get("kvm_plain", "")
                total_price_plain = request.POST.get("total_price_plain", "")
                client_adp_plain = request.POST.get("client_adp_plain", "")
                
                # Use plain values or parse formatted values
                if kvm_plain:
                    kvm_price = float(kvm_plain)
                else:
                    kvm_price = float(request.POST.get("kvm", "0").replace(" ", "").replace(",", "."))
                
                if total_price_plain:
                    total_price = float(total_price_plain)
                else:
                    total_price = float(request.POST.get("total_price", "0").replace(" ", "").replace(",", "."))
                
                if client_adp_plain:
                    down_payment = float(client_adp_plain)
                else:
                    down_payment = float(client_adp.replace(" ", "").replace(",", "."))
                
                # Validate required fields
                if not all([client_name, client_phone, client_passport, muddat, location, contract_number]):
                    messages.error(request, "Barcha majburiy maydonlarni to'ldiring.")
                    return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                
                # Validate payment data
                try:
                    payment_term = int(client_payment)
                    payment_date = int(pay_date)
                    
                    if payment_term < 0 or payment_term > 120:
                        messages.error(request, "To'lov muddati 0 dan 120 oygacha bo'lishi kerak.")
                        return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                    
                    if payment_date < 1 or payment_date > 30:
                        messages.error(request, "To'lov sanasi 1 dan 30 gacha bo'lishi kerak.")
                        return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                        
                except ValueError:
                    messages.error(request, "To'lov ma'lumotlarini to'g'ri kiriting.")
                    return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                
                # Check contract number uniqueness
                existing_contract = Client.objects.filter(contract=contract_number).exclude(id=contract.id).first()
                if existing_contract:
                    messages.error(request, "Bu shartnoma raqami allaqachon mavjud.")
                    return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                
                # Handle home selection for "Rasmiylashtirilmoqda" status
                if status == "Rasmiylashtirilmoqda":
                    if not selected_seat:
                        messages.error(request, "Iltimos, uyni tanlang.")
                        return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                    
                    # Get selected home
                    try:
                        selected_home = Home.objects.get(id=selected_seat)
                        
                        # Check if home is available (not busy or current contract's home)
                        if selected_home.home.busy and selected_home.id != contract.home.id:
                            messages.error(request, "Tanlangan uy band.")
                            return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                        
                        # Free previous home if changed
                        if contract.home and contract.home.id != selected_home.id:
                            old_home = contract.home
                            old_home.home.busy = False
                            old_home.home.save()
                        
                        # Update home selection
                        contract.home = selected_home
                        selected_home.home.busy = True
                        selected_home.home.save()
                        
                    except Home.DoesNotExist:
                        messages.error(request, "Tanlangan uy topilmadi.")
                        return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
                
                # Handle status changes
                old_status = contract.status
                if old_status != status:
                    if status == "Bekor qilingan" and contract.home:
                        # Free the home
                        contract.home.home.busy = False
                        contract.home.home.save()
                    elif status == "Tugallangan":
                        # Mark all payments as completed
                        Rasrochka.objects.filter(client=contract).update(
                            amount_paid=models.F('amount'),
                            pay_date=timezone.now()
                        )
                
                # Update client information
                client_info = contract.client
                client_info.full_name = client_name
                client_info.phone = client_phone
                client_info.phone2 = client_phone2 if client_phone2 else None
                client_info.heard = heard
                client_info.save()
                
                # Update contract
                contract.contract = contract_number
                contract.passport = client_passport
                contract.passport_muddat = muddat
                contract.location = location
                contract.status = status
                contract.term = payment_term
                contract.pay_date = payment_date
                contract.payment = down_payment
                contract.home_price = total_price
                contract.save()
                
                # Update home price if changed
                if contract.home and kvm_price > 0:
                    contract.home.home.price = kvm_price
                    contract.home.home.save()
                
                # Recreate payment schedule if payment terms changed
                if payment_term > 0 and (old_status != status or 
                                       contract.term != payment_term or 
                                       contract.payment != down_payment or
                                       contract.home_price != total_price):
                    recreate_payment_schedule_fixed(contract)
                
                messages.success(request, "Shartnoma muvaffaqiyatli yangilandi.")
                return redirect(next_url)
                
        except Exception as e:
            logger.error(f"Error updating contract {id}: {str(e)}")
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")
            return redirect(f"/contract/edit/{id}/?next={urlencode({'next': next_url})}")
    
    # GET request - prepare data for template
    try:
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
            
            home_list.append({
                "id": home.id,
                "building": home.building.id,
                "home_number": home.home.home_number,
                "padez_number": home.home.padez_number,
                "home_floor": home.home.home_floor,
                "field": str(home.home.field),
                "price": str(home.home.price),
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
        
        context = {
            "contract": contract,
            "cities": cities,
            "buildings": buildings,
            "result": json.dumps(result_data),
            "filter_params": filter_params,
            "next_url": next_url
        }
        
        return render(request, "contract/edit.html", context)
        
    except Exception as e:
        logger.error(f"Error loading contract edit page {id}: {str(e)}")
        messages.error(request, f"Ma'lumotlarni yuklashda xatolik: {str(e)}")
        return redirect(reverse('contract'))



def get_edit_context(contract, cities, buildings):
    """
    Edit sahifasi uchun kontekst tayyorlash (yangilangan versiya)
    """
    # Binolar ma'lumotlarini JSON formatda tayyorlash
    building_data = []
    for building in buildings:
        building_data.append({
            "id": building.pk,
            "name": building.name,
            "city": building.city.pk if building.city else None,
            "padez": building.padez,
            "padez_home": building.padez_home,
            "floor": building.floor,
            "status": "true" if building.status else "false",
        })
    
    # Uylar ma'lumotlarini tayyorlash
    home_data = []
    for home in Home.objects.all():
        home_c = Client.objects.filter(home__home=home.home).first()
        # Umumiy narxni to'g'ri hisoblash
        total_price = PriceCalculator.calculate_total_price(home.home.field, home.home.price)
        
        home_info = {
            "id": home.pk,
            "building": home.building.pk,
            "home": home.home.pk,
            "padez_number": home.home.padez_number,
            "home_number": home.home.home_number,
            "home_floor": home.home.home_floor,
            "field": home.home.field,
            "price": home.home.price,
            "total_price": total_price,  # To'g'ri hisoblangan umumiy narx
            "rooms": home.home.xona,
            "busy": "true" if home.home.busy else "false",
            "home_model_id": home.home.home_model_id or "",
            "floor_plan": home.home.floor_plan.url if home.home.floor_plan else '',
            "floor_plan_drawing": home.home.floor_plan_drawing.url if home.home.floor_plan_drawing else '',
        }
        
        if home_c:
            home_info["contract_status"] = home_c.status or ""
        
        home_data.append(home_info)
    
    # Shaharlar ma'lumotlarini tayyorlash
    city_data = []
    for city in cities:
        city_data.append({
            "id": city.pk,
            "name": city.name
        })
    
    result_data = {
        "city": city_data,
        "building": building_data,
        "home": home_data,
    }
    
    # Joriy shartnoma uchun umumiy narxni hisoblash
    current_total_price = get_contract_total_price(contract)
    
    return {
        'contract': contract,
        'cities': cities,
        'buildings': buildings,
        'result': json.dumps(result_data),
        'current_total_price': PriceCalculator.format_price_display(current_total_price),
    }


 

@user_passes_test
def ContractDelete(request, id):
    client_instance = get_object_or_404(Client, pk=id)

    # Free up the home
    if client_instance.home and client_instance.home.home:
        client_instance.home.home.busy = False
        client_instance.home.home.save()

    # Create a record in the trash
    ClientTrash.objects.create(
        client=client_instance.client,
        home=client_instance.home,
        passport=client_instance.passport,
        term=client_instance.term,
        payment=client_instance.payment,
        residual=client_instance.residual,
        oylik_tolov=client_instance.oylik_tolov,
        count_month=client_instance.count_month,
        status=client_instance.status,
        debt=client_instance.debt,
        created=client_instance.created,
    )

    # Delete all related Rasrochka entries
    Rasrochka.objects.filter(client=client_instance).delete()
    
    # Delete the contract
    client_instance.delete()
    
    messages.success(request, "Shartnoma muvaffaqiyatli o'chirildi.")
    return JsonResponse({"ok": True})

@login_required(login_url='login')
def JadvalPage(request, id):
    """
    To'lovlar jadvalini ko'rsatish uchun view funksiya.
    Bu funksiya shartnoma bo'yicha to'lovlar jadvalini ko'rsatadi va
    frontend uchun zarur bo'lgan barcha ma'lumotlarni tayyorlaydi.
    """
    if request.user.username == "financeadmin":
        return redirect("login")
    
    contract = get_object_or_404(Client, pk=id)
    rasrochka = Rasrochka.objects.filter(client=contract).order_by("month")
    home_price = contract.home_price
    
    # # Check if user is ceoadmin for special permissions
    # is_ceo_admin = request.user.username == "ceoadmin"
    
    # Get next URL for back navigation with filters
    next_url = get_contract_next_url(request)
    filters, params_dict = build_contract_filter_params(request)
    filter_params = build_contract_filter_url(params_dict)
    
    if request.method == "POST":
        payment_type = request.POST.get("payment-type")
        if payment_type == "monthly":
            return handle_monthly_payment(request, contract, id, next_url)
        elif payment_type == "custom":
            return handle_custom_payment(request, contract, id, next_url)
        else:
            messages.warning(request, "To'lov turi aniqlanmadi")
    
    payment_schedule_data = []
    total_amount = 0
    total_paid = 0
    total_remaining = 0
    
    for payment in rasrochka:
        payment_data = {
            'id': payment.id,
            'month': payment.month,
            'amount': int(str(payment.amount).replace(' ', '')),
            'amount_paid': int(str(payment.amount_paid).replace(' ', '')),
            'qoldiq': int(str(payment.qoldiq).replace(' ', '')),
            'date': payment.date.strftime('%Y-%m-%d'),
            'pay_date': payment.pay_date.strftime('%Y-%m-%d') if payment.pay_date else None,
            'is_initial': payment.month == 0,
            'is_paid': payment.qoldiq == 0,
            'is_partially_paid': payment.amount_paid > 0 and payment.qoldiq > 0,
            'can_pay': payment.qoldiq > 0 and contract.status != "Tugallangan",
            # 'can_admin_edit': is_ceo_admin and payment.amount_paid > 0  # Only CEO can edit paid amounts
        }
        payment_schedule_data.append(payment_data)
        total_amount += payment_data['amount']
        total_paid += payment_data['amount_paid']
        total_remaining += payment_data['qoldiq']
    
    months_count = len([p for p in payment_schedule_data if not p['is_initial']])
    
    contract_data = {
        'id': contract.id,
        'contract_number': contract.contract,
        'status': contract.status,
        'pay_date': contract.pay_date,
        'total_price': int(str(home_price).replace(' ', '')),
        'client_name': contract.client.full_name if contract.client else '',
        'home_info': f"{contract.home.building.name} - {contract.home.home.home_number}" if contract.home else ''
    }
    
    context = {
        "contract": contract,
        "rasrochka": rasrochka,
        "price": int(str(home_price).replace(' ', '')),
        "qolgan_price": int(str(contract.residual).replace(' ', '')),
        "pk": id,
        "payment_schedule_data": json.dumps(payment_schedule_data),
        "total_amount": total_amount,
        "total_paid": total_paid,
        "total_remaining": int(str(contract.residual).replace(' ', '')),
        "months_count": months_count,
        "contract_data": json.dumps(contract_data),
        "next_url": next_url,
        "filter_params": filter_params,
        # "is_ceo_admin": is_ceo_admin  # Pass to template
    }
    
    return render(request, "contract/list.html", context)


@login_required
@csrf_exempt
@require_POST
def admin_reset_payment(request, contract_id):
    # """
    # Admin function to reset payment to 0 (only for ceoadmin)
    # """
    # if request.user.username != "ceoadmin":
    #     return JsonResponse({'success': False, 'error': 'Ruxsat berilmagan'})
    
    try:
        data = json.loads(request.body)
        payment_id = data.get('payment_id')
        
        with transaction.atomic():
            # Get payment record
            payment = get_object_or_404(Rasrochka, id=payment_id)
            contract = get_object_or_404(Client, id=contract_id)
            
            # Store old amount for contract update
            old_paid_amount = payment.amount_paid
            
            # Reset payment
            payment.amount_paid = 0
            payment.qoldiq = payment.amount
            payment.pay_date = None
            payment.save()
            
            # Update contract residual
            contract.residual += old_paid_amount
            contract.debt = contract.residual > 0
            contract.save()
            
            return JsonResponse({
                'success': True,
                'message': 'To\'lov muvaffaqiyatli bekor qilindi',
                'new_qoldiq': payment.qoldiq,
                'new_residual': contract.residual
            })
            
    except Exception as e:
        logger.error(f"Error resetting payment: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
@csrf_exempt
@require_POST
def admin_edit_payment(request, contract_id):
    # """
    # Admin function to edit paid amount (only for ceoadmin)
    # """
    # if request.user.username != "ceoadmin":
    #     return JsonResponse({'success': False, 'error': 'Ruxsat berilmagan'})
    
    try:
        data = json.loads(request.body)
        payment_id = data.get('payment_id')
        # Decimal conversion qo'shildi
        new_paid_amount = Decimal(str(data.get('new_paid_amount', 0)))
        
        with transaction.atomic():
            # Get payment record
            payment = get_object_or_404(Rasrochka, id=payment_id)
            contract = get_object_or_404(Client, id=contract_id)
            
            # Validate new amount
            if new_paid_amount < 0:
                return JsonResponse({'success': False, 'error': 'To\'langan summa manfiy bo\'lishi mumkin emas'})
            
            if new_paid_amount > payment.amount:
                return JsonResponse({'success': False, 'error': 'To\'langan summa umumiy summadan oshib ketishi mumkin emas'})
            
            # Store old amount for contract update
            old_paid_amount = payment.amount_paid
            difference = new_paid_amount - old_paid_amount
            
            # Update payment
            payment.amount_paid = new_paid_amount
            payment.qoldiq = payment.amount - new_paid_amount
            
            # Set pay_date based on payment status
            if new_paid_amount > 0 and old_paid_amount == 0:
                payment.pay_date = timezone.now()
            elif new_paid_amount == 0:
                payment.pay_date = None
            
            payment.save()
            
            # Update contract residual
            contract.residual -= difference
            contract.debt = contract.residual > 0
            
            # Update contract status if needed
            if contract.residual <= 0 and contract.status == 'Rasmiylashtirilgan':
                contract.status = 'Tugallangan'
            elif contract.residual > 0 and contract.status == 'Tugallangan':
                contract.status = 'Rasmiylashtirilgan'
            
            contract.save()
            
            return JsonResponse({
                'success': True,
                'message': 'To\'lov muvaffaqiyatli o\'zgartirildi',
                'new_amount_paid': payment.amount_paid,
                'new_qoldiq': payment.qoldiq,
                'new_residual': contract.residual,
                'new_status': contract.status
            })
            
    except Exception as e:
        logger.error(f"Error editing payment: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)})

def handle_monthly_payment(request, contract: Client, contract_id, next_url):
    """
    Oylik to'lovni qayta ishlash uchun funksiya.
    Bu funksiya ma'lum bir oy uchun to'lovni qabul qiladi.
    """
    # To'lov ma'lumotlarini olish
    debt_id = request.POST.get("debt-id")
    summa = request.POST.get("amount")
    
    # Ma'lumotlar to'liqligini tekshirish
    if not debt_id or not summa:
        messages.warning(request, "To'lov ma'lumotlari to'liq emas")
        return render(
            request,
            "contract/list.html",
            {
                "contract": contract,
                "rasrochka": Rasrochka.objects.filter(client=contract).order_by("date"),
                "price": contract.home.home.price * contract.home.home.field,
                "pk": contract_id
            },
        )
    
    # To'lovni topish
    rasrorchka_obj = Rasrochka.objects.filter(pk=debt_id)
    
    if rasrorchka_obj.exists():
        value = rasrorchka_obj.first()
        
        if value.client:
            # To'lovni qo'shish - Decimal conversion qo'shildi
            summa_decimal = Decimal(str(int(summa.replace(' ', '').replace(',', ''))))
            value.amount_paid += summa_decimal
            value.pay_date = datetime.now()
            
            # Qoldiqni yangilash
            value.qoldiq = max(0, value.amount - value.amount_paid)
            value.save()
            
            # SMS matni tayyorlash
            # formatted_summa = "{:,}".format(int(summa.replace(' ', '').replace(",", " ")))
            
            # Shartnoma qoldig'ini yangilash - Decimal conversion qo'shildi
            contract.residual -= summa_decimal
            
            # Agar qoldiq 0 bo'lsa, shartnomani tugallangan deb belgilash
            if contract.residual <= 0:
                contract.debt = False
                if contract.status == 'Rasmiylashtirilgan':
                    contract.status = 'Tugallangan'
            else:
                contract.debt = True
                
            contract.save()
            
            formatted_residual = "{:,}".format(int(contract.residual)).replace(",", " ")
            
            messages.success(request, "To'lov muvaffaqiyatli qabul qilindi")
            
            # Frontend uchun to'lovlar jadvalini tayyorlash
            payment_schedule_data = []
            total_amount = 0
            total_paid = 0
            total_remaining = 0
            
            rasrochka = Rasrochka.objects.filter(client=contract).order_by("month")
            
            for payment in rasrochka:
                payment_data = {
                    'id': payment.id,
                    'month': payment.month,
                    'amount': float(payment.amount),
                    'amount_paid': float(payment.amount_paid),
                    'qoldiq': float(payment.qoldiq),
                    'date': payment.date.strftime('%Y-%m-%d'),
                    'pay_date': payment.pay_date.strftime('%Y-%m-%d') if payment.pay_date else None,
                    'is_initial': payment.month == 0,
                    'is_paid': payment.qoldiq == 0,
                    'can_pay': payment.qoldiq > 0 and contract.status != "Tugallangan"
                }
                payment_schedule_data.append(payment_data)
                
                total_amount += float(payment.amount)
                total_paid += float(payment.amount_paid)
                total_remaining += float(payment.qoldiq)
            
            # Oylar sonini hisoblash (boshlang'ich to'lovsiz)
            months_count = len([p for p in payment_schedule_data if not p['is_initial']])
            
            # Shartnoma ma'lumotlarini tayyorlash
            contract_data = {
                'id': contract.id,
                'contract_number': contract.contract,
                'status': contract.status,
                'pay_date': contract.pay_date,
                'total_price': int(contract.home.home.price * contract.home.home.field),
                'client_name': contract.client.full_name if contract.client else '',
                'home_info': f"{contract.home.building.name} - {contract.home.home.home_number}" if contract.home else ''
            }
            
            import json
            
            # Frontend uchun kontekst tayyorlash
            return render(
                request,
                "contract/list.html",
                {
                    "contract": contract,
                    "rasrochka": rasrochka,
                    "price": contract.home.home.price * contract.home.home.field,
                    "pk": contract_id,
                    "payment_schedule_data": json.dumps(payment_schedule_data),
                    "total_amount": int(total_amount),
                    "total_paid": int(total_paid),
                    "total_remaining": contract.residual,
                    "months_count": months_count,
                    "contract_data": json.dumps(contract_data),
                    "qolgan_price": contract.residual
                },
            )
    
    messages.warning(request, "Xonadon haqida ma'lumotlar aniqlanmadi")
    return render(
        request,
        "contract/list.html",
        {
            "contract": contract,
            "rasrochka": Rasrochka.objects.filter(client=contract).order_by("date"),
            "price": contract.home.home.price * contract.home.home.field,
            "pk": contract_id
        },
    )
    

def handle_custom_payment(request, contract: Client, contract_id, next_url):
    """
    Ixtiyoriy to'lovni qayta ishlash uchun funksiya.
    Bu funksiya ixtiyoriy miqdordagi to'lovni qabul qiladi va
    uni to'lanmagan oylarga taqsimlaydi.
    """
    # To'lov miqdorini olish
    custom_amount_str = request.POST.get("customAmount", "0")
    # Decimal conversion qo'shildi
    clean_amount = custom_amount_str.replace(' ', '').replace(',', '')
    custom_amount = Decimal(str(int(clean_amount)))

    
    # To'lov miqdorini tekshirish
    if custom_amount < 1:
        messages.warning(request, "To'lov miqdori kamida 1 so'm bo'lishi kerak")
        return redirect(f"/contract/{contract_id}/list/?next={urlencode({'next': next_url})}")
    
    # To'lanmagan oylarni olish (sana bo'yicha tartiblangan)
    unpaid_months = Rasrochka.objects.filter(
        client=contract, 
        qoldiq__gt=0
    ).order_by("date")
    
    # To'lanmagan oylar mavjudligini tekshirish
    if not unpaid_months.exists():
        messages.warning(request, "Barcha to'lovlar to'langan")
        return redirect(f"/contract/{contract_id}/list/?next={urlencode({'next': next_url})}")
    
    # To'lovni taqsimlash
    remaining_amount = custom_amount
    payments_made = 0
    last_month_paid = None
    
    # To'lovni oylar bo'yicha taqsimlash
    for month in unpaid_months:
        if remaining_amount <= 0:
            break
        
        # Ushbu oy uchun to'lov miqdorini hisoblash
        amount_to_pay = min(remaining_amount, month.qoldiq)
        
        # Oylik to'lovni yangilash
        month.amount_paid += amount_to_pay
        month.pay_date = datetime.now()
        
        # Qoldiqni yangilash
        month.qoldiq = max(0, month.amount - month.amount_paid)
        month.save()
        
        # Qolgan miqdorni kamaytirish
        remaining_amount -= amount_to_pay
        payments_made += 1
        last_month_paid = month
    
    # Shartnoma qoldig'ini yangilash - Decimal conversion qo'shildi
    contract.residual -= custom_amount
    
    # Agar qoldiq 0 bo'lsa, shartnomani tugallangan deb belgilash
    if contract.residual <= 0:
        contract.debt = False
        if contract.status == 'Rasmiylashtirilgan':
            contract.status = 'Tugallangan'
    else:
        contract.debt = True
        
    contract.save()
    
    # Muvaffaqiyatli xabar ko'rsatish
    if payments_made > 0:
        if last_month_paid and last_month_paid.qoldiq > 0:
            formatted_qoldiq = "{:,}".format(int(last_month_paid.qoldiq)).replace(",", " ")
            messages.success(
                request, 
                f"To'lov muvaffaqiyatli qabul qilindi. {last_month_paid.month}-oy uchun qolgan qarz: {formatted_qoldiq} so'm"
            )
        else:
            messages.success(request, f"To'lov muvaffaqiyatli qabul qilindi")
    else:
        messages.warning(request, "To'lov qabul qilinmadi")
    
    # Redirect back to payment schedule with filters
    return redirect(f"/contract/{contract_id}/list/?next={urlencode({'next': next_url})}")   

   
    
@login_required
def HomeAPIView(request):
    """Uylar ma'lumotlarini JSON formatda qaytaradi"""
    building_id = request.GET.get('building')
    padez_number = request.GET.get('padez')
    
    if building_id and padez_number:
        # Tanlangan bino va padez uchun uylarni olish
        homes = HomeInformation.objects.filter(
            home_instances__building_id=building_id,
            padez_number=padez_number
        )
        
        # Serialize the homes data including floor plan URL
        homes_data = []
        for home in homes:
            home_c = Client.objects.filter(home__home=home).first()
            home_data = {
                'id': home.id,
                'home_number': home.home_number,
                'field': home.field,
                'price': home.price,
                'busy': home.busy,
                'floor_plan': home.floor_plan.url if home.floor_plan else '',
                'contract_status': home_c.status if home_c.contract else None,
            }
            homes_data.append(home_data)
        
        return JsonResponse(homes_data, safe=False)
    
    return JsonResponse([], safe=False)

@login_required(login_url='login')
def JadvalDownload(request, id):
    """
    Shartnoma PDF yaratish (yangilangan versiya)
    round_to_100k funksiyasini ishlatmaslik
    """
    contract = get_object_or_404(Client, pk=id)
    
    if not contract.home or not contract.home.building or not contract.home.building.city:
        messages.error(request, "Shartnoma ma'lumotlari to'liq emas.")
        return redirect("contract")
    
    month_name = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"]
    month = month_name[contract.created.date().month - 1]
    
    # Umumiy narxni PriceCalculator orqali hisoblash
    total_price = PriceCalculator.calculate_total_price(
        contract.home.home.field, 
        contract.home.home.price
    )
    
    try:
        foiz = (contract.payment / total_price) * 100
        # Foizni 2 ta raqamgacha yaxlitlash, lekin agar butun son bo'lsa .00 ni ko'rsatmaslik
        if foiz == int(foiz):
            foiz_formatted = f"{int(foiz)}"
        else:
            foiz_formatted = f"{foiz:.2f}".rstrip('0').rstrip('.')
    except:
        foiz = 0
        foiz_formatted = "0"

    # Payment schedule ma'lumotlarini qo'shish
    rasrochka = Rasrochka.objects.filter(client=contract).order_by('month')

    # Find first payment (month=0) as down payment
    first_payment_obj = rasrochka.filter(month=0).first()
    down_payment = int(first_payment_obj.amount_paid if first_payment_obj else 0)
    remaining_balance = int(total_price - down_payment)
    down_payment_percentage = int((down_payment / total_price) * 100) if total_price > 0 else 0

    # O'zbek tilidagi oylar nomlari (lotin alifbosida)
    month_names_uz = {
        "1": "yanvar", "2": "fevral", "3": "mart", "4": "aprel", "5": "may", "6": "iyun",
        "7": "iyul", "8": "avgust", "9": "sentabr", "10": "oktabr", "11": "noyabr", "12": "dekabr"
    }

    # Generate payment schedule
    pay_list = []
    current_balance = int(contract.home_price - contract.payment)
    for i in rasrochka:
        if i.month > 0:  # Skip initial payment
            month_date = i.date
            payment_amount = current_balance - i.amount  # Ensure payment doesn't exceed current balance
            if current_balance > 0:
                pay_list.append({
                    "number": i.month,
                    "day": contract.pay_date or 15,  # Default to 15th if not set
                    "month": month_names_uz[f"{month_date.month}"],
                    "year": month_date.year,
                    "payment": i.amount,
                    "remaining": payment_amount
                })
                current_balance -= i.amount
            else:
                # If balance is already 0, add remaining months with 0 payment
                pay_list.append({
                    "number": i.month,
                    "day": contract.pay_date or 15,
                    "month": month_names_uz[month_date.month],
                    "year": month_date.year,
                    "payment": "0",
                    "remaining": "0"
                })

    html_content = render_to_string(
        "list.html",
        {
            'rounded_home_price': int(total_price),  # round_to_100k ni olib tashladik
            "pk": contract.contract,
            "contract": contract,
            "month": month, 
            "price": int(total_price),
            "mijoz_tolagan": int(contract.payment),
            "qoldiq": int(total_price - contract.payment),
            "price_text": number_to_words_uz(int(total_price)),  # round_to_100k ni olib tashladik
            "pay_text": number_to_words_uz(contract.payment),
            "foiz": foiz_formatted,
            "dr": qisqartirish(contract.client.full_name) if contract.client else "",
            # Payment schedule ma'lumotlari
            "total_price": PriceCalculator.format_price_display(total_price),
            "down_payment": PriceCalculator.format_price_display(down_payment),
            "remaining_balance": remaining_balance,  # round_to_100k ni olib tashladik
            "down_payment_percentage": down_payment_percentage,
            "pay_list": pay_list,
        },
    )

    font_config = FontConfiguration()
    pdf = HTML(string=html_content, base_url=request.build_absolute_uri()).write_pdf(font_config=font_config)

    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="tolov-jadvali-{id}.pdf"'
    return response

@user_passes_test
def BuildingInformation(request):
    city = City.objects.all()
    building = Building.objects.all()
    home = Home.objects.all()
    client = Client.objects.all()
    data = {"city": [], "building": [], "home": [], "client": []}
    
    for i in city:
        data["city"].append({
            "id": i.pk, 
            "name": i.name
        })
        
    for x in building:
        data["building"].append({
            "id": x.pk,
            "name": x.name,
            "city": x.city.pk if x.city else None,
            "city_name": x.city.name if x.city else "Ma'lumot yo'q",
            "padez": x.padez,
            "padez_home": x.padez_home,
            "floor": x.floor,
            "status": "true" if x.status else "false",
        })

    for y in home:
        home_c = Client.objects.filter(home__home=y.home).first()
        if home_c:
            data["home"].append({
                "id": y.pk,
                "building": y.building.pk,
                "home": y.home.pk,
                "padez_number": y.home.padez_number,
                "home_number": y.home.home_number,
                "home_floor": y.home.home_floor,
                "field": y.home.field,
                "price": y.home.price,
                "busy": "true" if y.home.busy else "false",
                "home_model_id": y.home.home_model_id or "",
                "floor_plan": y.home.floor_plan.url if y.home.floor_plan else '',
                "floor_plan_drawing": y.home.floor_plan_drawing.url if y.home.floor_plan_drawing else '',
                "contract_status":  home_c.status or "",
            })
        else:
            data["home"].append({
                "id": y.pk,
                "building": y.building.pk,
                "home": y.home.pk,
                "padez_number": y.home.padez_number,
                "home_number": y.home.home_number,
                "home_floor": y.home.home_floor,
                "field": y.home.field,
                "price": y.home.price,
                "busy": "true" if y.home.busy else "false",
                "home_model_id": y.home.home_model_id or "",
                "floor_plan": y.home.floor_plan.url if y.home.floor_plan else '',
                "floor_plan_drawing": y.home.floor_plan_drawing.url if y.home.floor_plan_drawing else '',
            })
        
    for v in client:
        if v.home:
            data["client"].append({
                "id": v.pk,
                "client_name": v.client.full_name if v.client else "Unknown",
                "client_phone": v.client.phone or "",
                "client_passport": v.passport,
                "home": v.home.pk,
                "building": v.home.building.pk,
                "padez_number": v.home.home.padez_number,
                "home_number": v.home.home.home_number,
            })
            
    return render(
        request=request,
        template_name="building/information.html",
        context={
            "city": city,
            "building": building,
            "home": home,
            "result": data,
        },
    )

@login_required(login_url='login')
def Statistika(request):
    start = datetime(2024, 10, 1)
    month_name = [
        "Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
        "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr",
    ]

    hozirgi_oy = datetime.now().replace(day=1)
    oylar = []

    # Start from the launch date
    oy = start
    while oy <= hozirgi_oy:
        oylar.append(oy)
        oy = (oy + timedelta(days=32)).replace(day=1)
        
    month_list = []
    number = 1
    for oy_boshi in oylar:
        oy_oxiri = (oy_boshi + timedelta(days=32)).replace(day=1) - timedelta(days=1)

        month = datetime.strptime(str(oy_boshi), "%Y-%m-%d %H:%M:%S").date()
        month_list.append({
            "number": number,
            "month": f"{month_name[month.month - 1]}. {month.year} - yil",
            "url": f"/statistics/download/{oy_boshi.date()}:::{oy_oxiri.date()}/",
        })
        number += 1

    return render(
        request=request,
        template_name="statistics.html",
        context={"month_list": month_list},
    )

@login_required(login_url='login')
def StatisticsDownloadAll(request):
    start = datetime(2024, 10, 1)
    month_name = [
        "Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
        "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr",
    ]

    hozirgi_oy = datetime.now().replace(day=1)
    oylar = []

    # Oylarni yaratish
    oy = start
    while oy <= hozirgi_oy:
        oylar.append(oy)
        oy = (oy + timedelta(days=32)).replace(day=1)

    # Hisobot ma'lumotlarini tayyorlash
    month_list = []
    number = 1
    for oy_boshi in oylar:
        oy_oxiri = (oy_boshi + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        contracts = Client.objects.filter(created__date__range=(oy_boshi, oy_oxiri))
        oylik_tushum = 0
        for contract in contracts:
            rasrochka = Rasrochka.objects.filter(
                client=contract, date__date__range=(oy_boshi, oy_oxiri)
            )
            for i in rasrochka:
                oylik_tushum += i.amount_paid
                
        month = datetime.strptime(str(oy_boshi), "%Y-%m-%d %H:%M:%S").date()
        month_list.append(
            [number, f"{month_name[month.month - 1]} {month.year}-yil", oylik_tushum]
        )
        number += 1

    # HTML tarkibini tayyorlash
    html_content = """
    <html>
        <head>
            <style>
            .title{
                font-size: 22px;
               text-align: center;
               border-bottom: 1px solid black;
                      font-family: "Times New Roman", Times, serif;
            }
                table {
                    width: 100%;
                    border-collapse: collapse;
                }
                th, td {
                    border: 1px solid black;
                    padding: 8px;
                    text-align: center;
                    font-size: 17px;
                      font-family: "Times New Roman", Times, serif;
                }
                th {
                    background-color: #f2f2f2;
                }
                .n{
                    width: 20%
                }
                 .m{
                    width: 40%
                }
                 .i{
                    width: 40%
                }
            </style>
        </head>
        <body>
            <h2 class="title">Oylik Tushum Hisoboti</h2>
            
            
            <table>
                <thead>
                    <tr>
                        <th class="n">N</th>
                        <th class="m">Oy kesimi</th>
                        <th class="i">Tushum (so'm)</th>
                    </tr>
                </thead>
                <tbody>
    """

    for row in month_list:
        html_content += f"""
                    <tr>
                        <td>{row[0]}</td>
                        <td>{row[1]}</td>
                        <td>{row[2]:,}</td>
                    </tr>
        """

    html_content += """
                </tbody>
            </table>
        </body>
    </html>
    """

    # PDFni yaratish
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="oylik_tushum.pdf"'

    pisa_status = pisa.CreatePDF(BytesIO(html_content.encode("utf-8")), dest=response)
    if pisa_status.err:
        return HttpResponse("PDF yaratishda xatolik yuz berdi", status=500)

    return response

def ClientDownload(request):
    # HTML tarkibini tayyorlash
    html_content = """
    <html>
        <head>
            <style>
            .title{
                font-size: 22px;
               text-align: center;
               border-bottom: 1px solid black;
                      font-family: "Times New Roman", Times, serif;
            }
                table {
                    width: 100%;
                    border-collapse: collapse;
                }
                th, td {
                    border: 1px solid black;
                    padding: 6px 4px;
                    text-align: center;
                    font-size: 15px;
                    font-family: "Times New Roman", Times, serif;
                }
                th {
                    background-color: #f2f2f2;
                }
                .n{
                    width: 20%
                }
                 .m{
                    width: 40%
                }
                 .i{
                    width: 40%
                }
            </style>
        </head>
        <body>
            <h2 class="title">Barcha mijzolar ro'yxati</h2>
            
            
            <table>
                <thead>
                    <tr>
                        <th class="n">N</th>
                        <th class="m">To'liq ismi</th>
                        <th class="i">Telefon raqami</th>
                        <th class="i">Qayerda eshitgan</th>
                        <th class="i">Qo'shilgan sanasi</th>
                    </tr>
                </thead>
                <tbody>
    """
    s = 1
    for row in ClientInformation.objects.all():
        html_content += f"""
                    <tr>
                        
                        <td>{s}</td>
                        <td>{row.full_name}</td>
                        <td>{row.phone or ""}\n {row.phone2 or ""}</td>
                        <td>{row.heard}</td>
                        <td>{row.created.date().strftime('%d.%m.%Y')}</td>
                    </tr>
        """
        s += 1

    html_content += """
                </tbody>
            </table>
        </body>
    </html>
    """

    # PDFni yaratish
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="mijzolar royxati.pdf"'

    pisa_status = pisa.CreatePDF(BytesIO(html_content.encode("utf-8")), dest=response)
    if pisa_status.err:
        return HttpResponse("PDF yaratishda xatolik yuz berdi", status=500)

    return response

def ClientDownloadExcel(request):
    wb = Workbook()
    ws = wb.active
    ws.title = "Mijozlar"

    # Header
    headers = [
        "N",
        "To'liq ismi",
        "Telefon raqami",
        "Qayerda eshitgan",
        "Qo'shilgan sanasi"
    ]
    ws.append(headers)

    # Data
    for idx, row in enumerate(ClientInformation.objects.all(), start=1):
        ws.append([
            idx,
            row.full_name,
            f"{row.phone or ''} {row.phone2 or ''}",
            row.heard,
            row.created.date().strftime('%d.%m.%Y')
        ])

    # Set column widths for better readability
    for i, column_width in enumerate([6, 30, 25, 20, 18], start=1):
        ws.column_dimensions[get_column_letter(i)].width = column_width

    # Prepare response
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="mijozlar_royxati.xlsx"'
    wb.save(response)
    return response


@login_required(login_url='login')
def StatisticsDownload(request, date):
    month_name = [
        "Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
        "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr",
    ]
    action = str(date).split(":::")
    start_date = action[0]
    end_date = action[1]

    contracts = Client.objects.filter(created__date__range=(start_date, end_date))
    contract = 0
    dcontract = 0
    for v in contracts:
        if v.status in ["Rasmiylashtirilgan", "Tugallangan"]:
            contract += 1
        if v.status == "Bekor qilingan":
            dcontract += 1

    clients = ClientInformation.objects.filter(
        created__date__range=(start_date, end_date)
    )
    rasrochka = Rasrochka.objects.filter(date__date__range=(start_date, end_date))
    s = rasrochka.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0

    # HTML tarkibini tayyorlash
    html_content = """
    <html>
        <head>
            <style>
            .title{
                font-size: 22px;
               text-align: center;
               border-bottom: 1px solid black;
                      font-family: "Times New Roman", Times, serif;
            }
                table {
                    width: 100%;
                    border-collapse: collapse;
                }
                th, td {
                    border: 1px solid black;
                    padding: 5px;
                    text-align: center;
                    font-size: 15px;
                      font-family: "Times New Roman", Times, serif;
                }
                .m {
                    border: 1px solid black;
                    font-weight: bold;
                }
                th {
                    background-color: #f2f2f2;
                }
                .n{
                    width: 20%
                }
            </style>
        </head>
        <body>
            <h2 class="title">Oylik tushum hisoboti.
    """
    html_content += f"""
     {month_name[int(str(start_date).split("-")[1]) - 1]}, {str(start_date).split("-")[0]} - yil</h2>
            
            
            <table>
                <tbody>"""
    html_content += f"""
                    <tr>
                        <td class="m">Barcha mijozlar</td>
                        <td>{len(clients)}</td>
                    </tr>
                    <tr>
                        <td class="m">Shartnomalar</td>
                        <td>             
                            <table>
                                <tbody>
                                    <tr> 
                                        <td class="m">Barchasi</td>
                                        <td>{len(contracts)}</td>
                                    </tr>
                                    <tr> 
                                        <td class="m">Rasmiylashtirilgan</td>
                                        <td>{contract}</td>
                                    </tr>
                                    <tr> 
                                        <td class="m">Bekor qilingan</td>
                                        <td>{dcontract}</td>
                                    </tr>
                                </tbody>
                            </table>
                        </td>
                    </tr>
                    <tr>
                        <td class="m">Umumiy tushum</td>
                        <td>{s:,} so'm</td>
                    </tr>
                    """

    html_content += """
                </tbody>
            </table>
        </body>
    </html>
    """

    # PDFni yaratish
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="Oylik tushum. {month_name[int(str(start_date).split("-")[1]) - 1]}, {str(start_date).split("-")[0]}.pdf"'
    )

    pisa_status = pisa.CreatePDF(BytesIO(html_content.encode("utf-8")), dest=response)
    if pisa_status.err:
        return redirect("statistika")

    return response

def number_to_words_uz(number):
    units = [
        "",
        "бир",
        "икки",
        "уч",
        "тўрт",
        "беш",
        "олти",
        "етти",
        "саккиз",
        "тўққиз",
    ]
    tens = [
        "",
        "ўн",
        "йигирма",
        "ўттиз",
        "қирқ",
        "эллик",
        "олтимиш",
        "етмиш",
        "саксон",
        "тўқсон",
    ]
    scales = ["", "минг", "миллион", "миллиард", "триллион", "квадриллион"]

    def integer_to_words(num):
        if num == 0:
            return "нол"
        words = []
        num_str = str(num)[::-1]
        groups = [num_str[i : i + 3] for i in range(0, len(num_str), 3)]

        for idx, group in enumerate(groups):
            group_word = []
            hundreds, remainder = divmod(int(group[::-1]), 100)
            tens_unit = remainder % 10
            tens_place = remainder // 10

            if hundreds > 0:
                group_word.append(units[hundreds] + " юз")

            if tens_place > 0:
                group_word.append(tens[tens_place])

            if tens_unit > 0:
                group_word.append(units[tens_unit])

            if group_word and scales[idx]:
                group_word.append(scales[idx])

            words = group_word + words

        return " ".join(words)

    integer_part = int(number)
    fractional_part = round(number % 1, 2)
    fractional_str = str(fractional_part)[2:] if fractional_part > 0 else None

    result = integer_to_words(integer_part)
    if fractional_str:
        result += f" бутун {integer_to_words(int(fractional_str))}"

    return result

def qisqartirish(full_name):
    parts = full_name.split()
    if len(parts) == 3 or len(parts) == 4:
        return f"{parts[0]} {parts[1][0].upper()}. {parts[2][0].upper()}"
    elif len(parts) == 2:
        return f"{parts[0]} {parts[1][0].upper()}."
    elif len(parts) == 1:
        return parts[0]
    return full_name


def round_to_100k(amount):
    return (amount // 100000) * 100000

@login_required(login_url='login')
def ContractCreatePDF(request, id):
    """
    Shartnoma PDF yaratish (yangilangan versiya)
    round_to_100k funksiyasini ishlatmaslik
    """
    contract = get_object_or_404(Client, pk=id)
    
    if not contract.home or not contract.home.building or not contract.home.building.city:
        messages.error(request, "Shartnoma ma'lumotlari to'liq emas.")
        return redirect("contract")
    
    month_name = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"]
    month = month_name[contract.created.date().month - 1]
    
    # Umumiy narxni PriceCalculator orqali hisoblash
    total_price = PriceCalculator.calculate_total_price(
        contract.home.home.field, 
        contract.home.home.price
    )
    
    try:
        foiz = (contract.payment / total_price) * 100
        # Foizni 2 ta raqamgacha yaxlitlash, lekin agar butun son bo'lsa .00 ni ko'rsatmaslik
        if foiz == int(foiz):
            foiz_formatted = f"{int(foiz)}"
        else:
            foiz_formatted = f"{foiz:.2f}".rstrip('0').rstrip('.')
    except:
        foiz = 0
        foiz_formatted = "0"

    # Payment schedule ma'lumotlarini qo'shish
    rasrochka = Rasrochka.objects.filter(client=contract).order_by('month')

    # Find first payment (month=0) as down payment
    first_payment_obj = rasrochka.filter(month=0).first()
    down_payment = int(first_payment_obj.amount_paid if first_payment_obj else 0)
    remaining_balance = int(total_price - down_payment)
    down_payment_percentage = int((down_payment / total_price) * 100) if total_price > 0 else 0

    # O'zbek tilidagi oylar nomlari (lotin alifbosida)
    month_names_uz = {
        "1": "yanvar", "2": "fevral", "3": "mart", "4": "aprel", "5": "may", "6": "iyun",
        "7": "iyul", "8": "avgust", "9": "sentabr", "10": "oktabr", "11": "noyabr", "12": "dekabr"
    }

    # Generate payment schedule
    pay_list = []
    current_balance = int(contract.home_price - contract.payment)
    for i in rasrochka:
        if i.month > 0:  # Skip initial payment
            month_date = i.date
            payment_amount = current_balance - i.amount  # Ensure payment doesn't exceed current balance
            if current_balance > 0:
                pay_list.append({
                    "number": i.month,
                    "day": contract.pay_date or 15,  # Default to 15th if not set
                    "month": month_names_uz[f"{month_date.month}"],
                    "year": month_date.year,
                    "payment": i.amount,
                    "remaining": payment_amount
                })
                current_balance -= i.amount
            else:
                # If balance is already 0, add remaining months with 0 payment
                pay_list.append({
                    "number": i.month,
                    "day": contract.pay_date or 15,
                    "month": month_names_uz[month_date.month],
                    "year": month_date.year,
                    "payment": "0",
                    "remaining": "0"
                })

    html_content = render_to_string(
        "shart.html",
        {
            'rounded_home_price': int(total_price),  # round_to_100k ni olib tashladik
            "pk": contract.contract,
            "contract": contract,
            "month": month, 
            "price": int(total_price),
            "mijoz_tolagan": int(contract.payment),
            "qoldiq": int(total_price - contract.payment),
            "price_text": number_to_words_uz(int(total_price)),  # round_to_100k ni olib tashladik
            "pay_text": number_to_words_uz(contract.payment),
            "foiz": foiz_formatted,
            "dr": qisqartirish(contract.client.full_name) if contract.client else "",
            # Payment schedule ma'lumotlari
            "total_price": PriceCalculator.format_price_display(total_price),
            "down_payment": PriceCalculator.format_price_display(down_payment),
            "remaining_balance": remaining_balance,  # round_to_100k ni olib tashladik
            "down_payment_percentage": down_payment_percentage,
            "pay_list": pay_list,
        },
    )

    font_config = FontConfiguration()
    pdf = HTML(string=html_content, base_url=request.build_absolute_uri()).write_pdf(font_config=font_config)

    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="shartnoma-{id}.pdf"'
    return response

    
    
def LoginPage(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        
        if not username or not password:
            return render(
                request=request,
                template_name="login.html",
                context={
                    "error": "Login va parol kiritilishi shart",
                },
            )
            
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("home")
        else:
            return render(
                request=request,
                template_name="login.html",
                context={
                    "error": "Login yoki parol noto'g'ri",
                    "userr": username,
                },
            )
    return render(request=request, template_name="login.html")

def LogoutPage(request):
    logout(request)
    return redirect("login")

def expenses_view(request):
    # Get filter parameters
    expense_type_id = request.GET.get('expense_type')
    building_id = request.GET.get('building')
    
    # Base queryset
    expenses = Expense.objects.all().order_by('-created')
    
    # Apply filters
    if expense_type_id:
        expenses = expenses.filter(expense_type_id=expense_type_id)
    if building_id:
        expenses = expenses.filter(building_id=building_id)
    
    # Calculate totals
    today = timezone.now().date()
    daily_total = expenses.filter(created__date=today).aggregate(Sum('amount'))['amount__sum'] or 0
    monthly_total = expenses.filter(created__month=today.month, created__year=today.year).aggregate(Sum('amount'))['amount__sum'] or 0
    total_expenses = expenses.aggregate(Sum('amount'))['amount__sum'] or 0
    
    # Format numbers with thousand separators
    daily_total = "{:,}".format(daily_total).replace(",", " ")
    monthly_total = "{:,}".format(monthly_total).replace(",", " ")
    total_expenses = "{:,}".format(total_expenses).replace(",", " ")
    
    # Get expense types and buildings for filters
    expense_types = ExpenseType.objects.all()
    buildings = Building.objects.all()
    
    context = {
        'expenses': expenses,
        'daily_total': daily_total,
        'monthly_total': monthly_total,
        'total_expenses': total_expenses,
        'expense_types': expense_types,
        'buildings': buildings,
        'selected_type': int(expense_type_id) if expense_type_id else None,
        'selected_building': int(building_id) if building_id else None,
    }
    
    return render(request, 'expenses/expenses.html', context)

@login_required(login_url='login')
def add_expense(request):
    if request.method == 'POST':
        try:
            amount = int(request.POST.get('amount', '0').replace(' ', ''))
            description = request.POST.get('description')
            expense_type_id = request.POST.get('expense_type')
            building_id = request.POST.get('building')
            payment_type = request.POST.get('payment_type')
            
            expense = Expense.objects.create(
                amount=amount,
                description=description,
                expense_type_id=expense_type_id,
                building_id=building_id if building_id else None,
                payment_type=payment_type
            )
            messages.success(request, "Chiqim muvaffaqiyatli qo'shildi")
            return redirect('expenses')
        except ValueError:
            messages.error(request, "Summa noto'g'ri formatda kiritildi")
        except Exception as e:
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")
        return redirect('expenses')
    
    expense_types = ExpenseType.objects.all()
    buildings = Building.objects.all()
    payment_types = [
        ('Naqd', 'Naqd'),
        ('Plastik', 'Plastik'),
        ('Hisobdan o\'tkazish', 'Hisobdan o\'tkazish')
    ]
    
    context = {
        'expense_types': expense_types,
        'buildings': buildings,
        'payment_types': payment_types
    }
    return render(request, 'expenses/add_expense.html', context)

def add_expense_type(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        ExpenseType.objects.create(name=name)
        return redirect('expenses')
    
    return render(request, 'expenses/add_expense_type.html')

def export_expenses_pdf(request):
    template_path = 'expenses/expenses_pdf.html'
    
    # Ma'lumotlarni olish
    expenses = Expense.objects.all().order_by('-created')
    total = expenses.aggregate(total=Sum('amount'))['total'] or 0
    
    context = {
        'expenses': expenses,
        'total': total,
        'today': datetime.now()
    }
    
    # Template ni yuklash
    template = get_template(template_path)
    html = template.render(context)
    
    # PDF yaratish
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="chiqimlar.pdf"'
    
    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse('PDF yaratishda xatolik yuz berdi')
    return response

@login_required(login_url='login')
def edit_expense(request, expense_id):
    expense = get_object_or_404(Expense, id=expense_id)
    
    if request.method == 'POST':
        try:
            amount = int(request.POST.get('amount', '0').replace(' ', ''))
            description = request.POST.get('description')
            expense_type_id = request.POST.get('expense_type')
            building_id = request.POST.get('building')
            payment_type = request.POST.get('payment_type')
            
            expense.amount = amount
            expense.description = description
            expense.expense_type_id = expense_type_id
            expense.building_id = building_id if building_id else None
            expense.payment_type = payment_type
            
            expense.save()
            messages.success(request, "Chiqim muvaffaqiyatli yangilandi")
            return redirect('expenses')
        except ValueError:
            messages.error(request, "Summa noto'g'ri formatda kiritildi")
        except Exception as e:
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")
        return redirect('expenses')
    
    expense_types = ExpenseType.objects.all()
    buildings = Building.objects.all()
    payment_types = [
        ('Naqd', 'Naqd'),
        ('Plastik', 'Plastik'),
        ('Hisobdan o\'tkazish', 'Hisobdan o\'tkazish')
    ]
    
    context = {
        'expense': expense,
        'expense_types': expense_types,
        'buildings': buildings,
        'payment_types': payment_types,
        'selected_type': expense.expense_type.id if expense.expense_type else None,
        'selected_building': expense.building.id if expense.building else None,
        'selected_payment': expense.payment_type
    }
    return render(request, 'expenses/edit_expense.html', context)

@login_required(login_url='login')
def delete_expense(request, expense_id):
    expense = get_object_or_404(Expense, id=expense_id)
    try:
        expense.delete()
        messages.success(request, "Chiqim muvaffaqiyatli o'chirildi")
    except Exception as e:
        messages.error(request, f"Xatolik yuz berdi: {str(e)}")
    return redirect('expenses')

@login_required(login_url='login')
def expense_types_view(request):
    expense_types = ExpenseType.objects.all().order_by('-created')
    
    # Har bir chiqim turi uchun statistika
    for expense_type in expense_types:
        total_amount = Expense.objects.filter(expense_type=expense_type).aggregate(Sum('amount'))['amount__sum'] or 0
        expense_type.total_amount = "{:,}".format(total_amount).replace(",", " ")
        expense_type.expenses_count = Expense.objects.filter(expense_type=expense_type).count()
    
    context = {
        'expense_types': expense_types
    }
    return render(request, 'expenses/expense_types.html', context)

@login_required(login_url='login')
def add_expense_type(request):
    if request.method == 'POST':
        try:
            name = request.POST.get('name')
            if name:
                ExpenseType.objects.create(name=name)
                messages.success(request, "Chiqim turi muvaffaqiyatli qo'shildi")
            else:
                messages.error(request, "Chiqim turi nomi kiritilmadi")
        except Exception as e:
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")
    return redirect('expense_types')

@login_required(login_url='login')
def edit_expense_type(request, type_id):
    expense_type = get_object_or_404(ExpenseType, id=type_id)
    
    if request.method == 'POST':
        try:
            name = request.POST.get('name')
            if name:
                expense_type.name = name
                expense_type.save()
                messages.success(request, "Chiqim turi muvaffaqiyatli yangilandi")
            else:
                messages.error(request, "Chiqim turi nomi kiritilmadi")
            return redirect('expense_types')
        except Exception as e:
            messages.error(request, f"Xatolik yuz berdi: {str(e)}")
            return redirect('expense_types')
    
    context = {
        'expense_type': expense_type
    }
    return render(request, 'expenses/edit_expense_type.html', context)

@login_required(login_url='login')
def delete_expense_type(request, type_id):
    expense_type = get_object_or_404(ExpenseType, id=type_id)
    try:
        # Chiqim turida bog'langan chiqimlar bor-yo'qligini tekshirish
        if Expense.objects.filter(expense_type=expense_type).exists():
            messages.error(request, "Bu chiqim turida chiqimlar mavjud. O'chirishdan oldin ularni boshqa turga o'tkazing")
        else:
            expense_type.delete()
            messages.success(request, "Chiqim turi muvaffaqiyatli o'chirildi")
    except Exception as e:
        messages.error(request, f"Xatolik yuz berdi: {str(e)}")
    return redirect('expense_types')


@login_required(login_url='login')
def ContractCreateWithDate(request):
    """
    YANGILANGAN: Sana bilan shartnoma yaratish funksiyasi
    Har bir bino uchun alohida shartnoma raqami (1-dan boshlab)
    """
    if request.user.username == "financeadmin":
        return redirect("login")
        
    if request.method == "POST":
        logger.info("=== CONTRACT CREATE WITH DATE DEBUG ===")
        logger.info("POST data:", dict(request.POST))
        
        # Extract form data
        city_sel = request.POST.get("city_sel")
        building_sel = request.POST.get("building_sel")
        padez_sel = request.POST.get("selected_padez")
        selected_home = request.POST.get("selected_home")
        client_name = request.POST.get("client_name")
        client_phone = request.POST.get("client_phone")
        client_phone2 = request.POST.get("client_phone2")
        client_passport = request.POST.get("client_passport")
        muddat = request.POST.get("muddat")
        olingan = request.POST.get("olingan")
        location = request.POST.get("location")
        location2 = request.POST.get("location2")
        client_payment = request.POST.get("client_payment")
        client_adp = request.POST.get("client_adp")
        status = request.POST.get("status")
        pay_date = request.POST.get("pay_date")
        heard = request.POST.get("heard")
        contract_date = request.POST.get("contract_date")  # New field for contract date

        # YANGI: Umumiy summa va m² narxini olish
        total_price_input = request.POST.get("total_price_plain") or request.POST.get("total_price")
        kvm_price_input = request.POST.get("kvm_plain") or request.POST.get("kvm")
        
        logger.info(f"Total price input: {total_price_input}")
        logger.info(f"KVM price input: {kvm_price_input}")

        # Validate contract date
        if not contract_date:
            messages.error(request, "Shartnoma sanasi kiritilmadi.")
            return redirect("contract-create-with-date")

        try:
            contract_date_obj = datetime.strptime(contract_date, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, "Shartnoma sanasi noto'g'ri formatda.")
            return redirect("contract-create-with-date")

        # Validate numeric fields
        try:
            client_phone = normalize_phone(client_phone)
            client_phone2 = normalize_phone(client_phone2) if client_phone2 else None
            client_payment = int(client_payment or 0)
            client_adp = PriceCalculator.parse_price_input(client_adp)
            pay_date = int(pay_date or 15)  # Default to 15th if not provided
        except ValueError:
            messages.error(
                request,
                "Telefon raqami, to'lov muddati, avans to'lovi va to'lov sanasi raqam bo'lishi kerak.",
            )
            return redirect("contract-create-with-date")

        # Find the selected home
        homee = Home.objects.filter(
            building=building_sel,
            home__padez_number=padez_sel,
            home__home_number=selected_home,
        )
        
        if not homee.exists():
            messages.error(request, "Tanlangan uy topilmadi.")
            return redirect("contract-create-with-date")
                
        home = homee.first()
        
        # Check if home is already busy
        if home.home.busy:
            messages.error(request, "Bu uy allaqachon band.")
            return redirect("contract-create-with-date")
        
        # YANGI: Bino uchun keyingi shartnoma raqamini olish
        contract_number = get_next_contract_number_for_building(home.building)
        logger.info(f"Next contract number for building {home.building.name}: {contract_number}")
        
        # YANGI: Narx hisoblash mantigi
        if total_price_input:
            # Agar umumiy summa kiritilgan bo'lsa, uni asosiy summa sifatida ishlatish
            total_price = PriceCalculator.parse_price_input(total_price_input)
            
            # M² narxini umumiy summadan hisoblash
            if home.home.field > 0:
                kvm_price = total_price / home.home.field
            else:
                kvm_price = PriceCalculator.parse_price_input(kvm_price_input) if kvm_price_input else home.home.price
            
            logger.info(f"Using total price as base: {total_price}")
            logger.info(f"Calculated m2 price: {kvm_price}")
            
        elif kvm_price_input:
            # Agar faqat m² narxi kiritilgan bo'lsa, umumiy summani hisoblash
            kvm_price = PriceCalculator.parse_price_input(kvm_price_input)
            total_price = PriceCalculator.calculate_total_price(home.home.field, kvm_price)
            
            logger.info(f"Using m2 price: {kvm_price}")
            logger.info(f"Calculated total price: {total_price}")
            
        else:
            # Agar hech narsa kiritilmagan bo'lsa, mavjud narxlarni ishlatish
            kvm_price = home.home.price
            total_price = PriceCalculator.calculate_total_price(home.home.field, kvm_price)
            
            logger.info(f"Using existing prices - m2: {kvm_price}, total: {total_price}")
            
        # Update home price if it has changed
        if kvm_price != home.home.price:
            home.home.price = kvm_price
            home.home.save()
            logger.info(f"Updated home price to: {kvm_price}")
                
        # Find or create client
        mijoz = ClientInformation.objects.filter(
            Q(full_name=client_name) & Q(phone=client_phone)
        ).first()
        
        if mijoz:
            # Update existing client
            mijoz.full_name = client_name
            mijoz.phone = client_phone
            mijoz.phone2 = client_phone2
            if heard:
                mijoz.heard = heard
            mijoz.save()
        else:
            # Create new client
            mijoz = ClientInformation.objects.create(
                full_name=client_name, 
                phone=client_phone,
                phone2=client_phone2,
                heard=heard or "Xech qayerda"
            )
        
        # Convert contract date to datetime for created field
        contract_datetime = timezone.make_aware(
            datetime.combine(contract_date_obj, datetime.min.time())
        )
        
        # Process payment terms (same logic as regular create but with custom date)
        if client_payment != 0:
            if client_adp != 0:
                # Full payment case
                if client_adp >= total_price:
                    contract = Client.objects.create(
                        client=mijoz,
                        contract=contract_number,
                        home=home,
                        passport=client_passport,
                        passport_muddat=muddat,
                        given=olingan,
                        location=location,
                        location2=location2,
                        term=0,
                        payment=client_adp,
                        residual=0,
                        oylik_tolov=0,
                        count_month=0,
                        residu=0,
                        status="Tugallangan",
                        debt=False,
                        pay_date=pay_date,
                        home_price=total_price,
                        created=contract_datetime,
                    )
                    Rasrochka.objects.create(
                        client=contract, 
                        amount=client_adp, 
                        month=0, 
                        amount_paid=client_adp, 
                        qoldiq=0, 
                        date=contract_datetime
                    )
                else:
                    # Installment payment case - YANGI HISOBLASH
                    remaining_amount = PriceCalculator.calculate_remaining_balance(total_price, client_adp)
                    
                    # YANGI: Maydon asosida oylik to'lov hisoblash
                    monthly_payment = PriceCalculator.calculate_monthly_payment_by_area(
                        total_price, client_adp, home.home.field, client_payment
                    )
                    
                    logger.info(f"With date - New calculation method:")
                    logger.info(f"Total price: {total_price}")
                    logger.info(f"Initial payment: {client_adp}")
                    logger.info(f"Remaining: {remaining_amount}")
                    logger.info(f"Area: {home.home.field}")
                    logger.info(f"Months: {client_payment}")
                    logger.info(f"Monthly payment: {monthly_payment}")

                    contract = Client.objects.create(
                        client=mijoz,
                        contract=contract_number,
                        home=home,
                        passport=client_passport,
                        passport_muddat=muddat,
                        given=olingan,
                        location=location,
                        location2=location2,
                        term=client_payment,
                        payment=client_adp,
                        residual=remaining_amount,
                        oylik_tolov=monthly_payment,
                        count_month=client_payment,
                        residu=0,
                        status=status,
                        debt=True,
                        pay_date=pay_date,
                        home_price=total_price,
                        created=contract_datetime,
                    )
                    
                    # Create initial payment record
                    Rasrochka.objects.create(
                        client=contract,
                        amount=client_adp,
                        month=0, 
                        amount_paid=client_adp,
                        qoldiq=0,
                        date=contract_datetime
                    )
                    
                    # Set the start date for installments based on contract date
                    start_date = contract_datetime.replace(day=pay_date)
                    if start_date.day < contract_datetime.day:
                        start_date = start_date + relativedelta(months=1)

                    # Create monthly payment records
                    remaining = remaining_amount
                    for month in range(1, client_payment + 1):
                        if month == client_payment:  # Last payment
                            amount = remaining
                        else:
                            amount = min(monthly_payment, remaining)
                        
                        # Calculate the next month date using relativedelta
                        payment_date = start_date + relativedelta(months=month)
                        
                        # Ensure the day doesn't exceed the month's last day
                        try:
                            payment_date = payment_date.replace(day=pay_date)
                        except ValueError:
                            # If pay_date is beyond the month's last day, use the last day
                            last_day = (payment_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                            payment_date = payment_date.replace(day=last_day.day)
                        
                        Rasrochka.objects.create(
                            client=contract,
                            amount=amount,
                            month=month, 
                            amount_paid=0,
                            qoldiq=amount,
                            date=payment_date
                        )
                        
                        remaining -= amount
            else:
                # No initial payment case - YANGI HISOBLASH
                remaining_amount = total_price
                
                # YANGI: Maydon asosida oylik to'lov hisoblash
                monthly_payment = PriceCalculator.calculate_monthly_payment_by_area(
                    total_price, 0, home.home.field, client_payment
                )
                
                logger.info(f"With date - No initial payment - monthly: {monthly_payment}")
                
                contract = Client.objects.create(
                    client=mijoz,
                    contract=contract_number,
                    home=home,
                    passport=client_passport,
                    passport_muddat=muddat,
                    given=olingan,
                    location=location,
                    location2=location2,
                    term=client_payment,
                    payment=0,
                    residual=remaining_amount,
                    oylik_tolov=monthly_payment,
                    count_month=client_payment,
                    residu=0,
                    status=status,
                    debt=True,
                    pay_date=pay_date,
                    home_price=total_price,
                    created=contract_datetime,
                )
                
                # Set the start date for installments based on contract date
                start_date = contract_datetime.replace(day=pay_date)
                if start_date.day < contract_datetime.day:
                    start_date = start_date + relativedelta(months=1)

                # Create monthly payment records
                remaining = remaining_amount
                for month in range(1, client_payment + 1):
                    if month == client_payment:  # Last payment
                        amount = remaining
                    else:
                        amount = min(monthly_payment, remaining)
                    
                    # Calculate the next month date using relativedelta
                    payment_date = start_date + relativedelta(months=month)
                    
                    # Ensure the day doesn't exceed the month's last day
                    try:
                        payment_date = payment_date.replace(day=pay_date)
                    except ValueError:
                        # If pay_date is beyond the month's last day, use the last day
                        last_day = (payment_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                        payment_date = payment_date.replace(day=last_day.day)
                    
                    Rasrochka.objects.create(
                        client=contract,
                        amount=amount,
                        month=month, 
                        amount_paid=0,
                        qoldiq=amount,
                        date=payment_date
                    )
                    
                    remaining -= amount
            
            # Mark home as busy (sold)
            home.home.busy = True
            home.home.save()
        else:
            # Zero payment term case (full payment)
            if client_adp >= total_price:
                contract = Client.objects.create(
                    client=mijoz,
                    contract=contract_number,
                    home=home,
                    passport=client_passport,
                    passport_muddat=muddat,
                    given=olingan,
                    location=location,
                    location2=location2,
                    term=0,
                    payment=client_adp,
                    residual=0,
                    oylik_tolov=0,
                    count_month=0,
                    residu=0,
                    status="Tugallangan",
                    debt=False,
                    pay_date=pay_date,
                    home_price=total_price,
                    created=contract_datetime,
                )
                Rasrochka.objects.create(
                    client=contract,
                    amount=client_adp,
                    month=0, 
                    amount_paid=client_adp,
                    qoldiq=0,
                    date=contract_datetime
                )
                home.home.busy = True
                home.home.save()
            else:
                messages.error(request, "To'lov muddati 0 bo'lsa, to'liq to'lov qilinishi kerak.")
                return redirect("contract-create-with-date")
        
        # Final status check
        if contract.residual <= 0:
            contract.debt = False
            contract.status = "Tugallangan"
            contract.save()
        
        # SMS yuborish
        # try:
        #     asyncio.run(send_sms(
        #         phone=contract.client.phone, 
        #         sms=f"Hurmatli {contract.client.full_name}. #{contract.contract} raqamli shartnoma bo'yicha qilgan to'lovingiz qabul qilindi. To'lov miqdori: {PriceCalculator.format_price_display(total_price)} so'm. Shartnoma bo'yicha qolgan to'lov miqdori: {int(contract.residual)} so'm. Mega Building MCHJ."
        #     ))
        # except Exception as e:
        #     logger.info(f"SMS yuborishda xatolik: {e}")
        
        messages.success(request, f"Shartnoma muvaffaqiyatli yaratildi. Bino: {home.building.name}, Shartnoma raqami: {contract_number}, Umumiy narx: {PriceCalculator.format_price_display(total_price)} so'm")
        return redirect("contract")

    # GET request handling (same as regular create)
    city = City.objects.all()
    building = Building.objects.all()
    home = Home.objects.all()

    data = {"city": [], "building": [], "home": []}

    for i in city:
        data["city"].append({
            "id": i.pk, 
            "name": i.name
        })
        
    for x in building:
        data["building"].append({
            "id": x.pk,
            "name": x.name,
            "city": x.city.pk if x.city else None,
            "padez": x.padez,
            "padez_home": x.padez_home,
            "floor": x.floor,
            "status": "true" if x.status else "false",
        })

    for y in home:
        home_c = Client.objects.filter(home__home=y.home).first()
        # Umumiy narxni to'g'ri hisoblash
        total_price = PriceCalculator.calculate_total_price(y.home.field, y.home.price)
        
        if home_c:
            data["home"].append({
                "id": y.pk,
                "building": y.building.pk,
                "home": y.home.pk,
                "padez_number": y.home.padez_number,
                "home_number": y.home.home_number,
                "home_floor": y.home.home_floor,
                "field": y.home.field,
                "price": y.home.price,
                "total_price": total_price,  # To'g'ri hisoblangan umumiy narx
                "rooms": y.home.xona,
                "busy": "true" if y.home.busy else "false",
                "home_model_id": y.home.home_model_id or "",
                "floor_plan": y.home.floor_plan.url if y.home.floor_plan else '',
                "floor_plan_drawing": y.home.floor_plan_drawing.url if y.home.floor_plan_drawing else '',
                "contract_status":  home_c.status or "",
            })
        else:
            data["home"].append({
                "id": y.pk,
                "building": y.building.pk,
                "home": y.home.pk,
                "padez_number": y.home.padez_number,
                "home_number": y.home.home_number,
                "home_floor": y.home.home_floor,
                "field": y.home.field,
                "price": y.home.price,
                "total_price": total_price,  # To'g'ri hisoblangan umumiy narx
                "rooms": y.home.xona,
                "busy": "true" if y.home.busy else "false",
                "home_model_id": y.home.home_model_id or "",
                "floor_plan": y.home.floor_plan.url if y.home.floor_plan else '',
                "floor_plan_drawing": y.home.floor_plan_drawing.url if y.home.floor_plan_drawing else '',
            })

    return render(
        request=request,
        template_name="contract/create-with-date.html",
        context={
            "city": city,
            "building": building,
            "home": home,
            "result": data,
        },
    )


@login_required
@require_http_methods(["POST"])
@csrf_exempt
def bulk_update_payments(request, contract_id=None):
    """
    To'lovlar jadvalini bulk update qilish uchun endpoint
    """
    try:
        # JSON ma'lumotlarni olish
        data = json.loads(request.body)
        changes = data.get('changes', [])

        # Frontend may send contract_id in the payload OR implicitly through the URL.
        # Support both cases by falling back to the URL parameter when the key is absent.
        client_id = data.get('contract_id') or contract_id  # contract_id == client_id in current data model
        
        
        if not client_id:
            return JsonResponse({
                'success': False,
                'error': 'Client ID talab qilinadi'
            })
        
        if not changes:
            return JsonResponse({
                'success': False,
                'error': 'Hech qanday o\'zgarish topilmadi'
            })
        
        # Mijozni tekshirish
        try:
            client = Client.objects.get(id=client_id)
        except Client.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Mijoz topilmadi'
            })
        
        # Transaction ichida barcha o'zgarishlarni amalga oshirish
        with transaction.atomic():
            updated_count = 0
            
            for change in changes:
                payment_id = change.get('payment_id')
                new_amount = change.get('amount')
                new_date = change.get('date')
                
                
                if not payment_id:
                    continue
                
                try:
                    # To'lov obyektini topish
                    payment = Rasrochka.objects.get(id=payment_id)
                    
                    
                    # Mijoz tegishliligini tekshirish
                    if payment.client.id != client.id:
                        continue
                    
                    # Yangi qiymatlarni o'rnatish
                    if new_amount is not None:
                        try:
                            payment.amount = Decimal(str(new_amount))
                            logger.info(f"Updated amount: {payment.amount}")
                        except (ValueError, TypeError) as e:
                            logger.info(f"Amount conversion error: {e}")
                            continue
                    
                    if new_date:
                        try:
                            # Sana formatini to'g'rilash
                            if isinstance(new_date, str):
                                payment.date = datetime.strptime(new_date, '%Y-%m-%d').date()
                            else:
                                payment.date = new_date
                            logger.info(f"Updated date: {payment.date}")
                        except (ValueError, TypeError) as e:
                            logger.info(f"Date conversion error: {e}")
                            continue
                    
                    # Qoldiqni qayta hisoblash
                    payment.qoldiq = payment.amount - payment.amount_paid
                    
                    payment.save()
                    updated_count += 1
                    logger.info(f"Payment saved successfully: {payment.id}")
                    
                except Rasrochka.DoesNotExist:
                    logger.info(f"Payment not found: {payment_id}")
                    continue
                except Exception as e:
                    logger.info(f"Error updating payment {payment_id}: {str(e)}")
                    continue
            
            logger.info(f"Total updated: {updated_count}")
            
            return JsonResponse({
                'success': True,
                'message': f'{updated_count} ta to\'lov yangilandi',
                'updated_count': updated_count
            })
    
    except json.JSONDecodeError as e:
        logger.info(f"JSON decode error: {e}")
        return JsonResponse({
            'success': False,
            'error': 'JSON format xato'
        })
    
    except Exception as e:
        logger.info(f"General error: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server xatosi: {str(e)}'
        })

# Qo'shimcha helper funksiya
def get_client_payments_summary(client_id):
    """
    Mijozning to'lovlar xulosasini olish
    """
    try:
        client = Client.objects.get(id=client_id)
        payments = Rasrochka.objects.filter(client=client)
        
        total_amount = sum(payment.amount for payment in payments)
        total_paid = sum(payment.amount_paid for payment in payments)
        total_remaining = total_amount - total_paid
        
        return {
            'client': client.name,
            'total_amount': total_amount,
            'total_paid': total_paid,
            'total_remaining': total_remaining,
            'payments_count': payments.count()
        }
    except Client.DoesNotExist:
        return None

    

@login_required
@require_POST
@csrf_protect
def update_months_count(request):
    """
    Shartnoma oylar sonini yangilash (to'langan oylarni saqlab qolish bilan)
    """
    if not request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': False, 'error': 'AJAX so\'rovi emas'})
    
    try:
        data = json.loads(request.body)
        contract_id = data.get('contract_id')
        new_months_count = data.get('months_count') or data.get('new_month_count')
        
        if not new_months_count:
            return JsonResponse({'success': False, 'error': 'Oylar soni kiritilmadi'})
        
        try:
            new_months_count = int(new_months_count)
        except (ValueError, TypeError):
            return JsonResponse({'success': False, 'error': 'Oylar soni raqam bo\'lishi kerak'})
        
        if new_months_count < 1:
            return JsonResponse({'success': False, 'error': 'Oylar soni kamida 1 bo\'lishi kerak'})
        
        if new_months_count > 120:
            return JsonResponse({'success': False, 'error': 'Oylar soni ko\'pi bilan 120 bo\'lishi mumkin'})
        
        # Import models
        from main.models import Rasrochka, Client
        from decimal import Decimal
        
        with transaction.atomic():
            # Shartnomani topish
            try:
                contract = get_object_or_404(Client, id=contract_id)
            except Client.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Shartnoma topilmadi'})
            except Exception as e:
                logging.error(f"Error finding client: {str(e)}")
                return JsonResponse({'success': False, 'error': 'Shartnoma topilmadi'})
            
            # Mavjud to'lovlarni olish (boshlang'ich to'lovdan tashqari)
            existing_payments = Rasrochka.objects.filter(client=contract).exclude(month=0).order_by('month')
            current_months_count = existing_payments.count()
            
            if new_months_count == current_months_count:
                return JsonResponse({'success': False, 'error': 'Oylar soni o\'zgarmadi'})
            
            # Boshlang'ich to'lovni olish
            initial_payment = Rasrochka.objects.filter(client=contract, month=0).first()
            initial_amount = Decimal(str(initial_payment.amount)) if initial_payment else Decimal('0')
            
            # Umumiy narx
            total_price = Decimal(str(contract.home_price or 0))
            
            # To'langan oylarni va ularning summalarini hisoblash
            paid_payments = existing_payments.filter(qoldiq__lte=0)  # To'liq to'langan oylar
            unpaid_payments = existing_payments.filter(qoldiq__gt=0)  # To'lanmagan yoki qisman to'langan oylar
            
            # To'langan oylarning umumiy summasi
            total_paid_amount = sum(Decimal(str(p.amount)) for p in paid_payments)
            
            # To'lanmagan oylarning qisman to'langan summasi
            partial_paid_amount = sum(Decimal(str(p.amount_paid)) for p in unpaid_payments)
            
            # Qolgan summa (to'lanishi kerak bo'lgan)
            remaining_amount = total_price - initial_amount - total_paid_amount - partial_paid_amount
            
            if remaining_amount < 0:
                remaining_amount = Decimal('0')
            
            # To'langan oylar soni
            paid_months_count = paid_payments.count()
            
            # Yangi oylar soni to'langan oylar sonidan kam bo'lsa xatolik
            if new_months_count < paid_months_count:
                return JsonResponse({
                    'success': False, 
                    'error': f'Yangi oylar soni ({new_months_count}) to\'langan oylar sonidan ({paid_months_count}) kam bo\'lishi mumkin emas'
                })
            
            # Yangi to'lanishi kerak bo'lgan oylar soni
            new_unpaid_months = new_months_count - paid_months_count
            
            if new_unpaid_months > 0 and remaining_amount > 0:
                # Yangi oylik to'lov miqdori
                new_monthly_payment = remaining_amount / new_unpaid_months
            else:
                new_monthly_payment = Decimal('0')
            
            if new_months_count > current_months_count:
                # Oylar sonini ko'paytirish
                
                # To'lanmagan oylarni yangilash
                for payment in unpaid_payments:
                    payment.amount = new_monthly_payment
                    payment.qoldiq = new_monthly_payment - Decimal(str(payment.amount_paid))
                    payment.save()
                
                # Yangi oylarni qo'shish
                from dateutil.relativedelta import relativedelta
                last_payment = existing_payments.last()
                base_date = last_payment.date if last_payment else contract.created.date()
                
                for month in range(current_months_count + 1, new_months_count + 1):
                    new_date = base_date + relativedelta(months=month - current_months_count)
                    Rasrochka.objects.create(
                        client=contract,
                        month=month,
                        amount=new_monthly_payment,
                        amount_paid=0,
                        qoldiq=new_monthly_payment,
                        date=new_date
                    )
            
            else:
                # Oylar sonini kamaytirish
                
                # Qaysi oylarni o'chirish kerakligini aniqlash
                payments_to_delete = existing_payments.filter(month__gt=new_months_count)
                
                # O'chiriladigan oylar ichida to'langan oylar bormi tekshirish
                paid_payments_to_delete = payments_to_delete.filter(qoldiq__lte=0)
                if paid_payments_to_delete.exists():
                    paid_months_list = list(paid_payments_to_delete.values_list('month', flat=True))
                    return JsonResponse({
                        'success': False, 
                        'error': f'To\'langan oylarni o\'chirib bo\'lmaydi. To\'langan oylar: {", ".join(map(str, paid_months_list))}'
                    })
                
                # O'chiriladigan oylarning qisman to'langan summalarini qaytarish
                partial_payments_to_return = sum(
                    Decimal(str(p.amount_paid)) for p in payments_to_delete.filter(amount_paid__gt=0)
                )
                
                # Ortiqcha oylarni o'chirish
                payments_to_delete.delete()
                
                # Qolgan to'lanmagan oylarni yangilash
                remaining_unpaid_payments = Rasrochka.objects.filter(
                    client=contract, 
                    month__gt=0, 
                    month__lte=new_months_count,
                    qoldiq__gt=0
                ).order_by('month')
                
                # Qaytarilgan summani qo'shish
                updated_remaining_amount = remaining_amount + partial_payments_to_return
                
                if remaining_unpaid_payments.exists() and updated_remaining_amount > 0:
                    new_monthly_payment = updated_remaining_amount / remaining_unpaid_payments.count()
                    
                    for payment in remaining_unpaid_payments:
                        payment.amount = new_monthly_payment
                        payment.qoldiq = new_monthly_payment - Decimal(str(payment.amount_paid))
                        payment.save()
            
            # Shartnoma qoldig'ini qayta hisoblash
            total_remaining = Rasrochka.objects.filter(client=contract).aggregate(
                total=Sum('qoldiq')
            )['total'] or 0
            contract.residual = total_remaining
            contract.months_count = new_months_count  # Oylar sonini yangilash
            contract.save()
        
        return JsonResponse({
            'success': True,
            'message': f'Oylar soni {new_months_count} ga o\'zgartirildi. To\'langan oylar saqlab qolindi.',
            'new_months_count': new_months_count
        })
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Update months error: {str(e)}")
        
        return JsonResponse({'success': False, 'error': f'Server xatoligi: {str(e)}'})
    
@login_required(login_url='login')
def NotificationsPage(request):
    """
    Muddati o'tib ketgan va yaqin qolgan shartnomalarni ko'rsatish
    """
    if request.user.username == "financeadmin":
        return redirect("login")
    
    from datetime import date, timedelta
    
    today = date.today()
    warning_days = 7  # 7 kun oldin ogohlantirish
    warning_date = today + timedelta(days=warning_days)
    
    # Barcha faol shartnomalarni olish
    active_contracts = Client.objects.filter(
        status__in=['Rasmiylashtirilmoqda', 'Rasmiylashtirilgan'],
        debt=True
    )
    
    overdue_contracts = []
    upcoming_contracts = []
    
    for contract in active_contracts:
        # Keyingi to'lov sanasini topish
        next_payment = Rasrochka.objects.filter(
            client=contract,
            qoldiq__gt=0
        ).order_by('date').first()
        
        if next_payment:
            payment_date = next_payment.date.date() if hasattr(next_payment.date, 'date') else next_payment.date
            
            # Muddati o'tib ketgan shartnomalar
            if payment_date < today:
                days_overdue = (today - payment_date).days
                contract.days_overdue = days_overdue
                contract.next_payment = next_payment
                overdue_contracts.append(contract)
            
            # Yaqin qolgan shartnomalar (7 kun ichida)
            elif payment_date <= warning_date:
                days_remaining = (payment_date - today).days
                contract.days_remaining = days_remaining
                contract.next_payment = next_payment
                upcoming_contracts.append(contract)
    
    # Har bir shartnoma uchun to'lov ma'lumotlarini qo'shish
    all_notifications = overdue_contracts + upcoming_contracts
    
    for contract in all_notifications:
        # To'lov ma'lumotlarini hisoblash
        rasrochka_entries = Rasrochka.objects.filter(client=contract).order_by("month")
        
        total_amount = rasrochka_entries.aggregate(Sum('amount'))['amount__sum'] or 0
        total_paid = rasrochka_entries.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        total_remaining = rasrochka_entries.aggregate(Sum('qoldiq'))['qoldiq__sum'] or 0
        
        initial_payment = rasrochka_entries.filter(month=0).first()
        initial_payment_amount = initial_payment.amount if initial_payment else 0
        
        monthly_payment = rasrochka_entries.filter(month__gt=0).first()
        monthly_payment_amount = monthly_payment.amount if monthly_payment else 0
        
        next_unpaid = rasrochka_entries.filter(qoldiq__gt=0).order_by('month').first()
        next_unpaid_month = next_unpaid.month if next_unpaid else None
        next_unpaid_amount = next_unpaid.qoldiq if next_unpaid else 0
        
        remaining_months = rasrochka_entries.filter(qoldiq__gt=0).count()
        is_in_debt = total_remaining > 0
        
        contract.payment_info = {
            'initial_payment': initial_payment_amount,
            'total_amount': total_amount,
            'total_paid': total_paid,
            'total_remaining': total_remaining,
            'monthly_payment': monthly_payment_amount,
            'next_unpaid_month': next_unpaid_month,
            'next_unpaid_amount': next_unpaid_amount,
            'remaining_months': remaining_months,
            'is_in_debt': is_in_debt,
        }
    
    # To'lov POST so'rovini qayta ishlash
    if request.method == "POST":
        payment_type = request.POST.get("payment-type")
        
        if payment_type == "custom":
            contract_id = request.POST.get("contract-id")
            custom_amount = request.POST.get("customAmount")
            custom_amount = int(int(custom_amount.replace(' ', '')))
            
            if not contract_id or not custom_amount:
                messages.warning(request, "To'lov ma'lumotlari to'liq emas")
            else:
                try:
                    contract = Client.objects.get(pk=contract_id)
                    custom_amount = int(custom_amount)
                    
                    # To'lovni qayta ishlash
                    rasrochka_entries = Rasrochka.objects.filter(
                        client=contract, 
                        qoldiq__gt=0
                    ).order_by('month')
                    
                    if rasrochka_entries.exists():
                        remaining_amount = custom_amount
                        
                        for entry in rasrochka_entries:
                            if remaining_amount <= 0:
                                break
                                
                            payment_for_this_month = min(remaining_amount, entry.qoldiq)
                            
                            entry.amount_paid += payment_for_this_month
                            entry.pay_date = timezone.now()
                            entry.save()
                            
                            remaining_amount -= payment_for_this_month
                    
                        contract.residual -= int(custom_amount)
                        
                        if contract.residual <= 0:
                            contract.debt = False
                            if contract.status == 'Rasmiylashtirilgan':
                                contract.status = 'Tugallangan'
                        
                        contract.save()
                        
                        messages.success(request, f"{"{:,}".format(custom_amount).replace(",", " ")} so'm miqdorida to'lov muvaffaqiyatli amalga oshirildi")
                    else:
                        messages.warning(request, "Barcha to'lovlar to'langan")
                except Client.DoesNotExist:
                    messages.warning(request, "Shartnoma topilmadi")
                except ValueError:
                    messages.warning(request, "To'lov miqdori noto'g'ri formatda")
        
        return redirect('notifications')
    
    context = {
        'overdue_contracts': overdue_contracts,
        'upcoming_contracts': upcoming_contracts,
        'overdue_count': len(overdue_contracts),
        'upcoming_count': len(upcoming_contracts),
        'total_notifications': len(overdue_contracts) + len(upcoming_contracts),
    }
    
    return render(request, 'notifications.html', context)