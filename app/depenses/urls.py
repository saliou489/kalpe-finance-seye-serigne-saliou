"""Adresses du tableau de bord, des transactions, des prévisions, des plafonds et des imports."""

from django.urls import path

from depenses import views

urlpatterns = [
    path("", views.tableau_de_bord, name="accueil"),
    path("transactions/", views.liste, name="transactions"),
    path("transactions/exporter/", views.exporter, name="exporter"),
    path("transactions/<int:transaction_id>/", views.detail, name="transaction"),
    path("transactions/<int:transaction_id>/corriger/", views.corriger, name="corriger"),
    path("corrections/", views.mes_corrections, name="corrections"),
    path("corrections/<int:correction_id>/", views.proposer, name="correction"),
    path("corrections/<int:correction_id>/oublier/", views.oublier, name="oublier"),
    path("corrections/<int:correction_id>/annuler-oubli/", views.annuler_oubli, name="annuler_oubli"),
    path("previsions/", views.previsions, name="previsions"),
    path("plafonds/", views.mes_plafonds, name="plafonds"),
    path("imports/", views.liste_imports, name="imports"),
    path("imports/nouveau/", views.importer, name="importer"),
    path("imports/<int:import_id>/", views.detail_import, name="import"),
    path("api/transactions/", views.api_liste, name="api_transactions"),
    path("api/transactions/<int:transaction_id>/", views.api_detail, name="api_transaction"),
    path("api/tableau-de-bord/", views.api_tableau_de_bord, name="api_tableau_de_bord"),
    path("api/previsions/", views.api_previsions, name="api_previsions"),
]
