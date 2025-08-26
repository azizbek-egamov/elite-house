"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from main.views import *
from main.schedule_views import update_payment_schedule, update_months_count, bulk_update_payments_schedule
from utils.contract_edit_manager import (
    contract_edit_view,
    get_payment_schedule_preview_ajax,
    check_payment_changes_ajax
)
from main import leads_views, bi_views

urlpatterns = [
    path("", HomePage, name="home"),
    
    path("login/", LoginPage, name="login"),
    path("loguot/", LogoutPage, name="loguot"),
    
    path("city/", CityPage, name="city"),
    path("city/create/", CityCreate, name="city-create"),
    path("city/delete/<int:id>/", CityDelete, name="city-delete"),
    path("city/edit/<int:id>/", CityEdit, name="city-edit"),
    
    path("building/", BuildingPage, name="building"),
    path("building/create/", BuildingCreate, name="building-create"),
    path("building/delete/<int:id>/", BuildingDelete, name="building-delete"),
    path("building/edit/<int:id>/", BuildingEdit, name="building-edit"),
    path("building/information/", BuildingInformation, name="building-info"),
    
    
    path("home/", HomePagee, name="homee"),
    path("home/create/", HomeCreate, name="home-create"),
    path("home/delete/<int:id>/", HomeDelete, name="home-delete"),
    path("home/edit/<int:id>/", HomeEdit, name="home-edit"),
    path("home/upload/", HomeUpload, name="home-upload"),
    path("home/download/", HomeDownload, name="home-download"),
    path("home/download-template/", download_demo, name="home-demo"),

    path("client/", ClientPage, name="client"),
    path("client/create/", ClientCreate, name="client-create"),
    path("client/delete/<int:id>/", ClientDelete, name="client-delete"),
    path("client/edit/<int:id>/", ClientEdit, name="client-edit"),
    path('client/export/', ClientDownload, name="export-client"),
    path('client/export/excel/', ClientDownloadExcel, name="export-client-excel"),

    path("contract/", ContractPage, name="contract"),
    path("contract/create/", ContractCreate, name="contract-create"),
    path("contract/delete/<int:id>/", ContractDelete, name="contract-delete"),
    path("contract/edit/<int:id>/", contract_edit_view, name="contract-edit"),
    path('ajax/payment-schedule-preview/', get_payment_schedule_preview_ajax, name='payment-schedule-preview'),
    path('ajax/check-payment-changes/', check_payment_changes_ajax, name='check-payment-changes'),
    path("contract/<int:id>/", ContractCreatePDF, name="contract-pdf"),
    path("contract/<int:id>/list/", JadvalPage, name="jadval"),
    path("contract/<int:id>/list/download/", JadvalDownload, name="jadval-download"),
    path('contract/bulk-update-payments/', bulk_update_payments, name='bulk-update-payments'),
    path('contract/update-months-count/', update_months_count, name='update-months-count'),
    path('contract/<int:contract_id>/admin-reset-payment/', admin_reset_payment, name='admin_reset_payment'),
    path('contract/<int:contract_id>/admin-edit-payment/', admin_edit_payment, name='admin_edit_payment'),
    path('api/homes/', HomeAPIView, name='home_api'),
    
    # Yangi schedule management URL'lar
    path('contract/<int:contract_id>/update-schedule/', update_payment_schedule, name='update_payment_schedule'),
    path('contract/<int:contract_id>/update-months/', update_months_count, name='update_months_count_schedule'),
    path('contract/bulk-update-schedule/', bulk_update_payments_schedule, name='bulk_update_payments_schedule'),
    
    # path("debtor/", DebtorPage, name="debtor"),

    path("statistics/", Statistika, name="statistika"),
    path("statistics/download/", StatisticsDownloadAll, name="statistika-all"),
    path("statistics/download/<str:date>/", StatisticsDownload, name="statistika-date"),
    
    # path('html_to_pdf/', html_to_pdf, name='html_to_pdf'),

    path('expenses/', expenses_view, name='expenses'),
    path('expenses/add/', add_expense, name='add_expense'),
    path('expenses/type/add/', add_expense_type, name='add_expense_type'),
    path('expenses/export/pdf/', export_expenses_pdf, name='export_expenses_pdf'),
    path('expenses/edit/<int:expense_id>/', edit_expense, name='edit_expense'),
    path('expenses/delete/<int:expense_id>/', delete_expense, name='delete_expense'),
    path('expense-types/', expense_types_view, name='expense_types'),
    path('expense-types/add/', add_expense_type, name='add_expense_type'),
    path('expense-types/edit/<int:type_id>/', edit_expense_type, name='edit_expense_type'),
    path('expense-types/delete/<int:type_id>/', delete_expense_type, name='delete_expense_type'),
    path("contract/create-with-date/", ContractCreateWithDate, name="contract-create-with-date"),
    
    path("notifications/", NotificationsPage, name="notifications"),
    
        path('leads/', leads_views.leads_kanban, name='leads_kanban'),
    path('leads/list/', leads_views.leads_list, name='leads_list'),
    path('leads/create/', leads_views.lead_create, name='lead_create'),
    path('leads/<int:lead_id>/edit/', leads_views.lead_edit, name='lead_edit'),
    path('leads/<int:lead_id>/detail/', leads_views.lead_detail, name='lead_detail'),
    path('leads/<int:lead_id>/delete/', leads_views.lead_delete, name='lead_delete'),
    path('leads/<int:lead_id>/convert/', leads_views.lead_convert_to_client, name='lead_convert_to_client'),
    path('leads/dashboard/', leads_views.leads_dashboard, name='leads_dashboard'),
    path('leads/quick-create/', leads_views.lead_quick_create, name='lead_quick_create'),
    path('leads/update-stage/', leads_views.update_lead_stage, name='update_lead_stage'),
    path('leads/update-stage-order/', leads_views.update_stage_order, name='update_stage_order'), # Bu endi ishlatilmaydi
    path('leads/stages/create/', leads_views.create_lead_stage, name='create_lead_stage'),
    path('leads/stages/edit/<int:stage_id>/', leads_views.edit_lead_stage, name='edit_lead_stage'),
    path('leads/stages/delete/<int:stage_id>/', leads_views.delete_lead_stage, name='delete_lead_stage'),
    path('leads/statistics/', leads_views.leads_statistics_view, name='leads_statistics'),
    
    # path('bi/', bi_views.bi_dashboard_view, name='bi_dashboard'),
    path('bi/contracts-payments/', bi_views.contracts_payments_dashboard_view, name='bi_contracts_payments'),
    path('bi/expenses/', bi_views.expenses_dashboard_view, name='bi_expenses'),
    path('bi/leads/', bi_views.leads_dashboard_view, name='bi_leads'),
]
