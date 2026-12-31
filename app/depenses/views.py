"""Pages de l'utilisateur connecté. Tableau de bord, transactions et prévisions existent aussi en JSON.

Aucune vue n'appelle les objets Transaction, Import ou Correction autrement que par .pour(request.user).
"""

import csv

from django.conf import settings
from django.contrib import messages
from django.contrib.humanize.templatetags.humanize import intcomma
from django.core.exceptions import TooManyFilesSent
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from depenses import corrections, plafonds
from depenses.importation import importer_releve
from depenses.models import Categorie, Correction, Import, Transaction
from depenses.previsions import LIMITES, prevoir_budget_de
from depenses.releves import FichierRefuse
from depenses.tableau import (
    Periode, PeriodeFausse, colonnes_du_graphique, construire_tableau, depenses_du_dernier_mois, lire_dates, operations_de,
)
from ml import config
from ml.libelles import sans_casse_ni_accents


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


# --- Tableau de bord (EF8)


@require_safe
def tableau_de_bord(request):
    erreur = ""
    try:
        tableau = construire_tableau(request.user, request.GET)
    except PeriodeFausse as e:
        erreur, tableau = str(e), construire_tableau(request.user, {})  # le mois de référence, avec le message
    alertes = tableau.get("alertes", [])  # déjà triées, la plus grave d'abord
    # Ce qui suit est pour la page seulement : l'API garde sa réponse
    categories = [c | {"reste": plafonds.reste(c["plafond"], c["depense_du_mois"]) if c["plafond"] else None}
                  for c in tableau.get("categories", [])]  # la plus chère d'abord
    dernieres = colonnes = []
    if "periode" in tableau:
        colonnes = colonnes_du_graphique(tableau["evolution"], tableau["prevision"])
        periode = Periode(tableau["periode"]["debut"], tableau["periode"]["fin"])
        dernieres = operations_de(request.user, periode).select_related("categorie")[:config.DERNIERES_OPERATIONS]
    contexte = {
        "t": tableau,
        "erreur": erreur,
        "choix": "mois" if erreur else request.GET.get("periode", "mois"),
        "periodes": [("mois", "Dernier mois"), ("3mois", "3 mois"), ("6mois", "6 mois")],
        "colonnes": colonnes,
        "alertes_visibles": alertes[:config.ALERTES_VISIBLES],
        "alertes_repliees": alertes[config.ALERTES_VISIBLES:],
        "categories_visibles": categories[:config.CATEGORIES_VISIBLES],
        "categories_repliees": categories[config.CATEGORIES_VISIBLES:],
        "dernieres_operations": dernieres,
        "score_minimum": round(config.SCORE_A_VERIFIER * 100),
    }
    return render(request, "depenses/tableau.html", contexte)


@require_safe
def api_tableau_de_bord(request):
    try:
        return JsonResponse(construire_tableau(request.user, request.GET))
    except PeriodeFausse as erreur:
        return JsonResponse({"erreur": str(erreur)}, status=400)


# --- Transactions


def chercher(lignes, recherche):
    """Opérations dont le libellé contient chaque mot cherché, sans tenir compte des majuscules ni des accents."""
    for mot in recherche.split():
        # Le libellé normalisé n'a ni accent ni majuscule, mais pas non plus les numéros : ceux-ci sont dans le libellé brut
        lignes = lignes.filter(Q(libelle_normalise__contains=sans_casse_ni_accents(mot)) | Q(libelle__icontains=mot))
    return lignes


def lire_recherche(request):
    # PostgreSQL refuse le caractère nul, qu'une adresse trafiquée peut contenir
    return request.GET.get("q", "").replace("\0", "").strip()[:config.RECHERCHE_MAX]


def filtrer(request, lignes):
    """Recherche et filtres de l'adresse : catégorie et dates. Rend aussi leur nom et les erreurs, à écrire sur la page."""
    noms, erreurs = [], []
    recherche = lire_recherche(request)
    if recherche:
        lignes, noms = chercher(lignes, recherche), [f"« {recherche} »"]
    code = request.GET.get("categorie")
    if code == "aucune":
        lignes, noms = lignes.filter(categorie=None), [*noms, "Non classée"]
    elif code:
        categorie = Categorie.objects.in_bulk().get(code)
        if categorie is None:
            erreurs.append("Catégorie inconnue : ce filtre est ignoré.")
        else:
            lignes, noms = lignes.filter(categorie=categorie), [*noms, categorie.libelle]
    if "du" in request.GET or "au" in request.GET:
        try:
            periode = lire_dates(request.GET)
            lignes, noms = lignes.entre(periode.debut, periode.fin), [*noms, str(periode)]
        except PeriodeFausse as erreur:
            erreurs.append(f"{erreur} Le filtre de dates est ignoré.")
    return lignes, " · ".join(noms), erreurs


@require_safe
def liste(request):
    toutes, nom_filtre, erreurs = filtrer(request, mes_transactions(request))
    for erreur in erreurs:
        messages.error(request, erreur)
    a_verifier = toutes.a_verifier()
    filtre = request.GET.get("a_verifier") == "1"
    contexte = {
        "nom_filtre": nom_filtre,
        "recherche": lire_recherche(request),
        "recherche_max": config.RECHERCHE_MAX,
        # Une nouvelle recherche garde les autres filtres, et repart de la première page
        "autres_filtres": [(nom, request.GET[nom]) for nom in ("categorie", "du", "au", "a_verifier") if nom in request.GET],
        "page": page_demandee(request, a_verifier if filtre else toutes),
        "filtre": filtre,
        "nb_toutes": toutes.count(),
        "nb_a_verifier": a_verifier.count(),
        "categories": Categorie.objects.order_by("libelle"),
    }
    return render(request, "depenses/liste.html", contexte)


def cellule(texte):
    """Un tableur exécute un texte qui commence par = + - ou @ comme une formule : l'apostrophe l'en empêche."""
    return f"'{texte}" if texte.startswith(("=", "+", "-", "@")) else texte


@require_safe
def exporter(request):
    """Les opérations de la liste en CSV, sur toutes ses pages, avec la même recherche et les mêmes filtres."""
    lignes, _, _ = filtrer(request, mes_transactions(request))  # un filtre faux est déjà signalé par la liste
    if request.GET.get("a_verifier") == "1":
        lignes = lignes.a_verifier()
    reponse = HttpResponse(content_type="text/csv; charset=utf-8",
                           headers={"Content-Disposition": 'attachment; filename="transactions.csv"'})
    reponse.write("\ufeff")  # BOM : sans lui, Excel affiche mal les accents
    fichier = csv.writer(reponse, delimiter=";")  # le séparateur d'Excel en français
    fichier.writerow(["Date", "Heure", "Libellé", "Catégorie", "Sens", "Montant (FCFA)", "Source", "Référence",
                      "Confiance (%)", "À vérifier"])
    for t in lignes:
        moment = timezone.localtime(t.date_heure)
        fichier.writerow([
            moment.strftime("%d/%m/%Y"), moment.strftime("%H:%M") if t.heure_connue else "", cellule(t.libelle),
            t.categorie or "Non classée", t.get_sens_display(), t.montant_fcfa, t.source, cellule(t.reference_origine),
            t.score_pourcent, "Oui" if t.a_verifier else "",
        ])
    return reponse


@require_safe
def detail(request, transaction_id):
    # La transaction d'un autre n'est pas dans la liste filtrée : 404, comme si elle n'existait pas
    transaction = get_object_or_404(mes_transactions(request), pk=transaction_id)
    return render(request, "depenses/detail.html",
                  {"t": transaction, "categories": Categorie.objects.order_by("libelle")})


# --- Corrections (EF6)


def mes_preferences(request):
    return (Correction.objects.pour(request.user).filter(retenue=True)
            .select_related("transaction", "categorie_corrigee"))


@require_POST
def corriger(request, transaction_id):
    transaction = get_object_or_404(mes_transactions(request), pk=transaction_id)
    suite = request.POST.get("suite", "")
    # Une page de l'application seulement, jamais un autre site
    if not (suite.startswith("/") and url_has_allowed_host_and_scheme(suite, allowed_hosts=None)):
        suite = "transactions"
    # Recherche dans les 15 catégories, et non dans la base : une valeur trafiquée ne peut pas la gêner
    categorie = Categorie.objects.in_bulk().get(request.POST.get("categorie"))
    if categorie is None:
        messages.error(request, "Choisissez une catégorie dans la liste.")
        return redirect(suite)
    correction = corrections.corriger(transaction, categorie)
    if not correction.retenue:
        messages.success(request, f"« {transaction.libelle} » est en {categorie}. Ce libellé ne dit pas chez qui : "
                                  "les autres opérations ne changeront pas.")
        return redirect(suite)
    messages.success(request, f"C'est retenu : « {transaction.libelle} » ira en {categorie}, "
                              "dès le prochain relevé importé.")
    return redirect("correction", correction.id) if corrections.operations_a_changer(correction) else redirect(suite)


@require_http_methods(["GET", "HEAD", "POST"])
def proposer(request, correction_id):
    """Opérations déjà importées du même commerce : elles ne changent que si l'utilisateur le demande (D-21)."""
    correction = get_object_or_404(mes_preferences(request), pk=correction_id)
    if request.method == "POST":
        nombre = corrections.changer_operations(correction, request.POST.getlist("operations"))
        messages.success(request, f"Opérations changées : {nombre}.")
        return redirect("transactions")
    contexte = {"c": correction, "operations": corrections.operations_a_changer(correction)}
    return render(request, "depenses/proposition.html", contexte)


@require_safe
def mes_corrections(request):
    preferences = mes_preferences(request).order_by("-date_correction", "-id")
    return render(request, "depenses/corrections.html", {"page": page_demandee(request, preferences)})


@require_POST
def oublier(request, correction_id):
    correction = get_object_or_404(mes_preferences(request), pk=correction_id)
    corrections.oublier(correction)
    messages.success(request, f"« {correction.transaction.libelle} » est oublié : le modèle classera les prochaines "
                              "opérations. Celles déjà importées ne changent pas.",
                     extra_tags=str(correction.id))  # base.html en fait le bouton « Annuler »
    return redirect("corrections")


@require_POST
def annuler_oubli(request, correction_id):
    correction = get_object_or_404(Correction.objects.pour(request.user).select_related("transaction", "categorie_corrigee"),
                                   pk=correction_id)
    libelle = correction.transaction.libelle
    if corrections.annuler_oubli(correction):
        messages.success(request, f"« {libelle} » est de nouveau retenu en {correction.categorie_corrigee}.")
    else:
        messages.error(request, f"« {libelle} » reste oublié : vous avez corrigé ce commerce plus récemment.")
    return redirect("corrections")


# --- Prévision (EF7)


@require_safe
def previsions(request):
    budget = prevoir_budget_de(request.user)
    # Toutes les barres de la page ont la même échelle : la plus longue est le plus gros montant
    plus_haut = max((c[nom] for c in budget.get("categories", []) for nom in ("dernier", "prevu")), default=0)
    contexte = {"b": budget, "plus_haut": plus_haut, "limites": LIMITES, "mois_minimum": config.MOIS_MINIMUM}
    return render(request, "depenses/previsions.html", contexte)


@require_safe
def api_previsions(request):
    return JsonResponse(prevoir_budget_de(request.user) | {"limites": LIMITES})


# --- Plafonds (EF8)


@require_http_methods(["GET", "HEAD", "POST"])
def mes_plafonds(request):
    lignes, budget = plafonds.formulaire_de(request.user)
    dernier_mois, depenses = depenses_du_dernier_mois(request.user)
    for ligne in lignes:
        suivi = ligne["plafond"] and dernier_mois
        ligne["reste"] = plafonds.reste(ligne["plafond"], depenses.get(ligne["code"], 0)) if suivi else None
    reprises = "reprendre" in request.POST
    if request.method == "POST":
        for ligne in lignes:
            ligne["saisie"] = request.POST.get(ligne["code"], "")
            if reprises and ligne["propose"]:
                ligne["saisie"] = intcomma(ligne["propose"])  # recopiée dans la case : l'utilisateur doit encore enregistrer
        if not reprises:
            montants = plafonds.lire_saisie(lignes)
            if not any(ligne["erreur"] for ligne in lignes):
                plafonds.enregistrer(request.user, montants)
                messages.success(request, "Vos plafonds sont enregistrés.")
                return redirect("plafonds")
    contexte = {
        "lignes": lignes,
        "b": budget,
        "dernier_mois": dernier_mois,
        "reprises": reprises,
        "nb_erreurs": sum(bool(ligne["erreur"]) for ligne in lignes),
        "marge": config.MARGE_PLAFOND,
        "mois_minimum": config.MOIS_MINIMUM,
    }
    return render(request, "depenses/plafonds.html", contexte)


# --- Imports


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
