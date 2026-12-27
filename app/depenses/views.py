"""Transactions de l'utilisateur connecté, en page et en JSON.

Aucune vue n'appelle Transaction.objects autrement que par .pour(request.user).
"""

from django.conf import settings
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from depenses.models import Transaction


def mes_transactions(request):
    """Lignes de l'utilisateur seulement ; select_related évite une requête par ligne pour la catégorie."""
    return Transaction.objects.pour(request.user).select_related("categorie")


def page_demandee(request):
    # get_page accepte un numéro absent ou faux et rend alors la première ou la dernière page
    return Paginator(mes_transactions(request), settings.TRANSACTIONS_PAR_PAGE).get_page(request.GET.get("page"))


def en_json(t):
    return {
        "id": t.id,
        "date_heure": t.date_heure.isoformat(),
        "source": t.source,
        "libelle": t.libelle,
        "type_operation": t.type_operation,
        "montant_fcfa": t.montant_fcfa,
        "sens": t.sens,
        "categorie": t.categorie_id,
        "score_confiance": t.score_confiance,
        "origine_categorie": t.origine_categorie,
    }


@require_safe
def liste(request):
    return render(request, "depenses/liste.html", {"page": page_demandee(request)})


@require_safe
def detail(request, transaction_id):
    # La transaction d'un autre n'est pas dans la liste filtrée : 404, comme si elle n'existait pas
    transaction = get_object_or_404(mes_transactions(request), pk=transaction_id)
    return render(request, "depenses/detail.html", {"t": transaction})


@require_safe
def api_liste(request):
    page = page_demandee(request)
    return JsonResponse({
        "total": page.paginator.count,
        "page": page.number,
        "pages": page.paginator.num_pages,
        "transactions": [en_json(t) for t in page],
    })


@require_safe
def api_detail(request, transaction_id):
    transaction = mes_transactions(request).filter(pk=transaction_id).first()
    if transaction is None:
        return JsonResponse({"erreur": "Transaction introuvable."}, status=404)
    return JsonResponse(en_json(transaction))
