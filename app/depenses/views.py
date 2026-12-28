"""Transactions et imports de l'utilisateur connecté ; les transactions existent aussi en JSON.

Aucune vue n'appelle Transaction.objects ni Import.objects autrement que par .pour(request.user).
"""

from django.conf import settings
from django.core.exceptions import TooManyFilesSent
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods, require_safe

from depenses.importation import importer_releve
from depenses.models import Import, Transaction
from depenses.releves import FichierRefuse


def mes_transactions(request):
    """Lignes de l'utilisateur seulement ; select_related évite une requête par ligne pour la catégorie."""
    return Transaction.objects.pour(request.user).select_related("categorie")


def page_demandee(request, lignes):
    # get_page accepte un numéro absent ou faux et rend alors la première ou la dernière page
    return Paginator(lignes, settings.TRANSACTIONS_PAR_PAGE).get_page(request.GET.get("page"))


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
        "a_verifier": t.a_verifier,
        "origine_categorie": t.origine_categorie,
    }


@require_safe
def liste(request):
    toutes = mes_transactions(request)
    a_verifier = toutes.a_verifier()
    filtre = request.GET.get("a_verifier") == "1"
    contexte = {
        "page": page_demandee(request, a_verifier if filtre else toutes),
        "filtre": filtre,
        "nb_toutes": toutes.count(),
        "nb_a_verifier": a_verifier.count(),
    }
    return render(request, "depenses/liste.html", contexte)


@require_safe
def detail(request, transaction_id):
    # La transaction d'un autre n'est pas dans la liste filtrée : 404, comme si elle n'existait pas
    transaction = get_object_or_404(mes_transactions(request), pk=transaction_id)
    return render(request, "depenses/detail.html", {"t": transaction})


def importer_fichier(utilisateur, fichier):
    """Importe un fichier envoyé. Un fichier refusé donne un message, sans empêcher les autres."""
    bilan = {"nom": fichier.name, "releve": None, "erreur": ""}
    if fichier.size > settings.TAILLE_MAX_RELEVE_MO * 1_000_000:
        return bilan | {"erreur": f"Fichier trop gros : {settings.TAILLE_MAX_RELEVE_MO} Mo au maximum."}
    contenu = fichier.read()
    if len(contenu.splitlines()) > settings.LIGNES_MAX_RELEVE:
        return bilan | {"erreur": f"Fichier trop gros : {settings.LIGNES_MAX_RELEVE} lignes au maximum."}
    try:
        return bilan | {"releve": importer_releve(utilisateur, fichier.name, contenu)}
    except FichierRefuse as erreur:
        return bilan | {"erreur": str(erreur)}


@require_http_methods(["GET", "HEAD", "POST"])
def importer(request):
    # Le bilan s'affiche sans redirection : recharger la page renvoie les fichiers, mais n'ajoute que des doublons
    bilans = [importer_fichier(request.user, f) for f in request.FILES.getlist("fichiers")]
    erreur = "Choisissez au moins un fichier." if request.method == "POST" and not bilans else ""
    contexte = {
        "bilans": bilans,
        "erreur": erreur,
        "taille_max": settings.TAILLE_MAX_RELEVE_MO,
        "fichiers_max": settings.DATA_UPLOAD_MAX_NUMBER_FILES,
    }
    return render(request, "depenses/importer.html", contexte)


def demande_refusee(request, exception):
    """Page 400. Django compte les fichiers avant d'appeler importer() : le message ne peut venir que d'ici."""
    trop_de_fichiers = isinstance(exception, TooManyFilesSent)
    contexte = {"fichiers_max": settings.DATA_UPLOAD_MAX_NUMBER_FILES if trop_de_fichiers else None}
    return render(request, "400.html", contexte, status=400)


@require_safe
def liste_imports(request):
    imports = Import.objects.pour(request.user).order_by("-date_import", "-id")
    return render(request, "depenses/imports.html", {"page": page_demandee(request, imports)})


@require_safe
def detail_import(request, import_id):
    releve = get_object_or_404(Import.objects.pour(request.user), pk=import_id)
    rejets = releve.lignes_rejetees.order_by("numero_ligne")
    return render(request, "depenses/import_detail.html", {"i": releve, "page": page_demandee(request, rejets)})


@require_safe
def api_liste(request):
    page = page_demandee(request, mes_transactions(request))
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
