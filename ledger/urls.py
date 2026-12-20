from django.urls import path

from .credit import terms_view
from .payroll import pay as wage_pay
from .owner_report import owner as owner_report, export as owner_export
from . import views, checkout_views, khata_views

from .obligations import commitment, remind

urlpatterns = [
    path("requests/<int:id>/remind/", remind),
    path("commitments/", commitment),
    path("commitments/<int:id>/advance/", commitment),
    path("api/owner/", owner_report, {"api": True}),
    path("export/", owner_export),
    path("wages/<int:id>/pay/", wage_pay),
    path("requests/<int:id>/terms/", terms_view),
    path("charges/<int:id>/order/", checkout_views.order),
    path("attempts/<int:id>/verify/", checkout_views.verify),
    path("bills/", views.bills, name="bills"),
    path("api/bills/", views.bills, {"api": True}),
    path("farmers/<int:id>/bill/", views.statement, name="farmer-bill"),
    path("api/farmers/<int:id>/bill/", views.statement, {"api": True}),
    path("collections/", views.collections, name="collections"),
    path("api/collections/", views.collections, {"api": True}),
    path("charges/<int:id>/pay/", views.pay, name="charge-pay"),
    # Digital Khata & Accounts Receivable ERP routes
    path("finance/", khata_views.overview, name="finance-overview"),
    path("finance/farmers/", khata_views.farmers_view, name="finance-farmers"),
    path("finance/farmers/<int:id>/", khata_views.farmer_profile_view, name="finance-farmer-detail"),
    path("finance/farmers/<int:id>/statement/", khata_views.farmer_statement_view, name="finance-farmer-statement"),
    path("finance/farmers/<int:id>/statement/csv/", khata_views.farmer_statement_csv, name="finance-farmer-statement-csv"),
    path("finance/farmers/<int:id>/statement/pdf/", khata_views.farmer_statement_pdf, name="finance-farmer-statement-pdf"),
    path("finance/farmers/<int:id>/remind/", khata_views.remind_farmer_cmd, name="finance-farmer-remind"),
    path("finance/farmers/<int:id>/credit-limit/", khata_views.credit_limit_cmd, name="finance-farmer-credit-limit"),
    path("finance/invoices/", khata_views.invoices_view, name="finance-invoices"),
    path("finance/invoices/<int:id>/", khata_views.invoice_detail_view, name="finance-invoice-detail"),
    path("finance/invoices/<int:id>/pdf/", khata_views.invoice_pdf, name="finance-invoice-pdf"),
    path("finance/invoices/<int:id>/remind/", khata_views.remind_invoice_cmd, name="finance-invoice-remind"),
    path("finance/invoices/<int:id>/adjustments/", khata_views.adjustment_cmd, name="finance-invoice-adjustments"),
    path("finance/invoices/<int:id>/write-off/", khata_views.write_off_cmd, name="finance-invoice-write-off"),
    path("finance/villages/", khata_views.villages_view, name="finance-villages"),
    path("finance/villages/csv/", khata_views.villages_csv, name="finance-villages-csv"),
    path("finance/villages/<int:id>/", khata_views.village_detail_view, name="finance-village-detail"),
    path("finance/villages/<int:id>/remind/", khata_views.remind_village_cmd, name="finance-village-remind"),
    path("finance/ageing/", khata_views.ageing_view, name="finance-ageing"),
    path("finance/ageing/csv/", khata_views.ageing_csv, name="finance-ageing-csv"),
    path("finance/reminders/", khata_views.reminders_view, name="finance-reminders"),
    path("finance/reminders/bulk/", khata_views.remind_bulk_cmd, name="finance-reminders-bulk"),
    path("finance/reminders/policy/", khata_views.update_policy_cmd, name="finance-reminders-policy"),
    path("finance/credit/", khata_views.credit_view, name="finance-credit"),
    path("finance/write-offs/", khata_views.write_offs_view, name="finance-write-offs"),
    path("finance/adjustments/<int:id>/approve/", khata_views.decide_write_off_cmd, {"decision": "approve"}, name="finance-adjustment-approve"),
    path("finance/adjustments/<int:id>/reject/", khata_views.decide_write_off_cmd, {"decision": "reject"}, name="finance-adjustment-reject"),
    path("finance/adjustments/<int:id>/reverse/", khata_views.reverse_write_off_cmd, name="finance-adjustment-reverse"),
    path("finance/adjustments/<int:id>/recover/", khata_views.recover_write_off_cmd, name="finance-adjustment-recover"),
]
