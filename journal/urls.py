from django.urls import path

from journal.views import (
    dashboard_view,
    delete_decision_view,
    journal_list_view,
    record_decision_view,
    update_decision_experience_view,
)

urlpatterns = [
    path("dashboard/", dashboard_view, name="dashboard"),
    path("journal/", journal_list_view, name="journal_list"),
    path("journal/record/<slug:product_slug>/", record_decision_view, name="record_decision"),
    path("journal/update/<int:entry_id>/", update_decision_experience_view, name="update_decision"),
    path("journal/delete/<int:entry_id>/", delete_decision_view, name="delete_decision"),
]
