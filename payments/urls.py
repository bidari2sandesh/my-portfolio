from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("dashboard/payments/", views.PaymentsDashboardView.as_view(), name="dashboard"),
    path("dashboard/payments/events/", views.EventPaymentListView.as_view(), name="event_list"),
    path("dashboard/payments/events/<int:event_id>/", views.EventPaymentDetailView.as_view(), name="event_detail"),
    path(
        "dashboard/payments/events/<int:event_id>/summary/",
        views.EventPaymentSummaryUpdateView.as_view(),
        name="event_summary_edit",
    ),
    path(
        "dashboard/payments/events/<int:event_id>/client-payments/add/",
        views.ClientPaymentCreateView.as_view(),
        name="client_payment_add",
    ),
    path(
        "dashboard/payments/client-payments/<int:pk>/edit/",
        views.ClientPaymentUpdateView.as_view(),
        name="client_payment_edit",
    ),
    path(
        "dashboard/payments/client-payments/<int:pk>/delete/",
        views.ClientPaymentDeleteView.as_view(),
        name="client_payment_delete",
    ),
    path(
        "dashboard/payments/client-payments/<int:pk>/receipt/",
        views.ClientPaymentReceiptView.as_view(),
        name="client_payment_receipt",
    ),
    path(
        "dashboard/payments/events/<int:event_id>/staff-assignments/add/",
        views.StaffAssignmentCreateView.as_view(),
        name="staff_assignment_add",
    ),
    path(
        "dashboard/payments/staff-assignments/<int:pk>/edit/",
        views.StaffAssignmentUpdateView.as_view(),
        name="staff_assignment_edit",
    ),
    path(
        "dashboard/payments/staff-assignments/<int:pk>/delete/",
        views.StaffAssignmentDeleteView.as_view(),
        name="staff_assignment_delete",
    ),
    path(
        "dashboard/payments/staff-assignments/<int:assignment_id>/payments/add/",
        views.StaffPaymentCreateView.as_view(),
        name="staff_payment_add",
    ),
    path(
        "dashboard/payments/staff-payments/<int:pk>/edit/",
        views.StaffPaymentUpdateView.as_view(),
        name="staff_payment_edit",
    ),
    path(
        "dashboard/payments/staff-payments/<int:pk>/delete/",
        views.StaffPaymentDeleteView.as_view(),
        name="staff_payment_delete",
    ),
    path(
        "dashboard/payments/staff-payments/<int:pk>/voucher/",
        views.StaffPaymentVoucherView.as_view(),
        name="staff_payment_voucher",
    ),
    path(
        "dashboard/payments/events/<int:event_id>/expenses/add/",
        views.ExpenseItemCreateView.as_view(),
        name="expense_item_add",
    ),
    path(
        "dashboard/payments/expenses/<int:pk>/edit/",
        views.ExpenseItemUpdateView.as_view(),
        name="expense_item_edit",
    ),
    path(
        "dashboard/payments/expenses/<int:pk>/delete/",
        views.ExpenseItemDeleteView.as_view(),
        name="expense_item_delete",
    ),
    path(
        "dashboard/payments/expenses/<int:item_id>/payments/add/",
        views.ExpensePaymentCreateView.as_view(),
        name="expense_payment_add",
    ),
    path(
        "dashboard/payments/expense-payments/<int:pk>/edit/",
        views.ExpensePaymentUpdateView.as_view(),
        name="expense_payment_edit",
    ),
    path(
        "dashboard/payments/expense-payments/<int:pk>/delete/",
        views.ExpensePaymentDeleteView.as_view(),
        name="expense_payment_delete",
    ),
    path("dashboard/payments/ledger/", views.LedgerListView.as_view(), name="ledger"),
    path("dashboard/payments/reports/", views.PaymentReportsView.as_view(), name="reports"),
    path(
        "dashboard/payments/reports/export/<str:report_key>/",
        views.PaymentReportExportView.as_view(),
        name="report_export",
    ),
    path(
        "dashboard/payments/reports/print/",
        views.PrintablePaymentReportView.as_view(),
        name="report_print",
    ),
    path("dashboard/payments/my-records/", views.MyPaymentRecordsView.as_view(), name="my_records"),
]
