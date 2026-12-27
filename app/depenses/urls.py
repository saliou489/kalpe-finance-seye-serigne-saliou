"""Adresses des transactions."""

from django.urls import path
from django.views.generic import RedirectView

from depenses import views

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="transactions"), name="accueil"),
    path("transactions/", views.liste, name="transactions"),
    path("transactions/<int:transaction_id>/", views.detail, name="transaction"),
    path("api/transactions/", views.api_liste, name="api_transactions"),
    path("api/transactions/<int:transaction_id>/", views.api_detail, name="api_transaction"),
]
