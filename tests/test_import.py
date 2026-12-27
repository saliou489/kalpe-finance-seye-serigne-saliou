"""Import des relevés dans la base : doublons (EF4), rejets (EF3), cloisonnement et durée."""

import threading
import time

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection

from depenses.importation import importer_releve
from depenses.models import Import, LigneRejetee, Transaction
from depenses.releves import LIBELLE_MAX, REFERENCE_MAX, TYPE_MAX
from test_releves import BANQUE, DONNEES, EXEMPLE, WAVE

pytestmark = pytest.mark.django_db


def importer(utilisateur, nom):
    """Bilan d'un import : (ajoutées, doublons, rejetées)."""
    bilan = importer_releve(utilisateur, nom, (DONNEES / nom).read_bytes())
    return bilan.nb_ajoutees, bilan.nb_doublons, bilan.nb_rejetees


def envoyer(client, *fichiers):
    return client.post("/imports/nouveau/", {"fichiers": [SimpleUploadedFile(nom, octets) for nom, octets in fichiers]})


def releve_wave(nombre):
    lignes = [f"WV{i:07d},2026-01-{i % 28 + 1:02d}T10:00:00Z,Boutique Numéro {i},-{1000 + i},XOF\n" for i in range(nombre)]
    return (WAVE + "".join(lignes)).encode()


# --- Doublons (EF4)


@pytest.mark.parametrize("premier, second, bilans", [
    ("wave_janvier_mars.csv", "wave_mars_avril.csv", [(4, 0, 0), (1, 2, 0)]),
    ("wave_mars_avril.csv", "wave_janvier_mars.csv", [(3, 0, 0), (2, 2, 0)]),
])
def test_mars_compte_une_seule_fois_dans_les_deux_ordres(awa, premier, second, bilans):
    assert [importer(awa, premier), importer(awa, second)] == bilans
    mars = Transaction.objects.pour(awa).filter(date_heure__month=3)
    assert mars.count() == 2 and Transaction.objects.pour(awa).count() == 5


@pytest.mark.parametrize("nom, nombre", [("wave_janvier_mars.csv", 4), ("orange_money.csv", 3), ("banque.csv", 4)])
def test_meme_fichier_envoye_deux_fois(awa, nom, nombre):
    assert importer(awa, nom) == (nombre, 0, 0)
    assert importer(awa, nom) == (0, nombre, 0)
    assert Transaction.objects.pour(awa).count() == nombre
    assert Import.objects.pour(awa).count() == 2  # l'historique garde les deux envois


def test_deux_lignes_bancaires_identiques_gardees_puis_non_doublees(awa):
    for _ in range(2):
        importer(awa, "banque.csv")
        assert Transaction.objects.pour(awa).filter(libelle="RETRAIT DAB PLATEAU", montant_fcfa=20000).count() == 2


def test_identifiant_repete_dans_le_fichier_est_un_doublon(awa):
    ligne = "WV1,2026-01-04T09:12:30Z,Taxi,-500,XOF\n"
    bilan = importer_releve(awa, "w.csv", (WAVE + ligne + ligne).encode())
    assert (bilan.nb_ajoutees, bilan.nb_doublons, bilan.nb_rejetees) == (1, 1, 0)


def test_meme_fichier_chez_deux_utilisateurs(awa, moussa):
    assert importer(awa, "orange_money.csv") == importer(moussa, "orange_money.csv") == (3, 0, 0)
    assert Transaction.objects.pour(awa).count() == Transaction.objects.pour(moussa).count() == 3


@pytest.mark.django_db(transaction=True)
def test_deux_imports_en_meme_temps(awa):
    """Même relevé, lignes en ordre inverse : ni erreur, ni blocage mutuel, ni doublon."""
    contenu = releve_wave(1500)  # plus d'un lot
    entete, *lignes = contenu.splitlines(keepends=True)
    fichiers = [contenu, entete + b"".join(reversed(lignes))]
    depart, bilans = threading.Barrier(2), []

    def lancer(octets):
        try:
            depart.wait(timeout=10)
            bilans.append(importer_releve(awa, "w.csv", octets))
        finally:
            connection.close()  # chaque fil a sa propre connexion à PostgreSQL

    fils = [threading.Thread(target=lancer, args=[octets]) for octets in fichiers]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()
    assert len(bilans) == 2
    assert sum(b.nb_ajoutees for b in bilans) == sum(b.nb_doublons for b in bilans) == 1500
    assert Transaction.objects.pour(awa).count() == 1500


# --- Ce qui est enregistré


def test_operation_non_classee_et_rattachee_a_son_import(awa):
    importer(awa, "orange_money.csv")
    t = Transaction.objects.pour(awa).get(reference_origine="OM8000001")
    assert (t.libelle, t.libelle_normalise, t.type_operation) == (
        "Achat crédit téléphone", "achat credit telephone", "achat_credit")
    assert t.import_releve == Import.objects.get() and t.categorie is None and t.origine_categorie == ""


def test_tailles_verifiees_par_les_lecteurs_identiques_a_celles_de_la_base():
    tailles = [Transaction._meta.get_field(champ).max_length for champ in ("reference_origine", "type_operation", "libelle")]
    assert tailles == [REFERENCE_MAX, TYPE_MAX, LIBELLE_MAX]


def test_libelle_le_plus_long_accepte(awa):
    # « ﷺ » devient 18 lettres une fois normalisé : le pire cas pour la taille des colonnes
    bilan = importer_releve(awa, "b.csv", (BANQUE + "05/01/2026;" + "ﷺ" * 255 + ";2 147 483 647,00;").encode())
    assert bilan.nb_ajoutees == 1


def test_erreur_en_cours_d_import_n_enregistre_rien(awa, monkeypatch):
    def panne(*args, **kwargs):
        raise RuntimeError("panne")

    monkeypatch.setattr(LigneRejetee.objects, "bulk_create", panne)  # après l'écriture des transactions
    with pytest.raises(RuntimeError):
        importer(awa, "banque.csv")
    assert not Import.objects.exists() and not Transaction.objects.exists()


# --- Pages


def test_plusieurs_fichiers_a_la_fois_et_nom_trompeur(client_awa, awa):
    reponse = envoyer(
        client_awa,
        ("banque.csv", (DONNEES / "wave_janvier_mars.csv").read_bytes()),  # le nom ment, le contenu décide
        ("photo.csv", b"\x89PNG\x00\x00"),
        ("exemple.csv", EXEMPLE.read_bytes()),
    )
    page = reponse.content.decode()
    assert reponse.status_code == 200 and "pas un fichier texte" in page
    # Le fichier refusé n'empêche pas les deux autres
    assert list(Import.objects.pour(awa).order_by("id").values_list("nom_fichier", "source")) == [
        ("banque.csv", "Wave"), ("exemple.csv", "Banque")]


def test_lignes_rejetees_listees_avec_leur_motif(client_awa, awa):
    envoyer(client_awa, ("exemple.csv", EXEMPLE.read_bytes()))
    bilan = Import.objects.pour(awa).get()
    assert (bilan.nb_ajoutees, bilan.nb_doublons, bilan.nb_rejetees) == (2, 0, 12)
    page = client_awa.get(f"/imports/{bilan.id}/").content.decode()
    assert "Débit et crédit remplis" in page and "15/01/2026;Boutique Keur Fatou;dix mille;" in page


def test_contenu_rejete_affiche_sans_etre_execute(client_awa, awa):
    envoyer(client_awa, ("w.csv", (WAVE + "<script>alert(1)</script>").encode()))
    page = client_awa.get(f"/imports/{Import.objects.pour(awa).get().id}/").content.decode()
    assert "&lt;script&gt;" in page and "<script>" not in page


@pytest.mark.parametrize("octets, message", [
    (b"", "Le fichier est vide"),
    (b"a,b\n1,2\n", "Format non reconnu"),
    (b"\x00\x01\x02", "pas un fichier texte"),
    (b"x" * 1_000_001, "1 Mo au maximum"),
    (WAVE.encode() + b"a\n" * 50, "50 lignes au maximum"),
])
def test_fichier_refuse_message_clair_et_rien_d_enregistre(client_awa, settings, octets, message):
    settings.LIGNES_MAX_RELEVE = 50
    reponse = envoyer(client_awa, ("f.csv", octets))
    assert reponse.status_code == 200 and message in reponse.content.decode()
    assert not Import.objects.exists() and not Transaction.objects.exists()


def test_envoi_sans_fichier(client_awa):
    assert "Choisissez au moins un fichier" in client_awa.post("/imports/nouveau/").content.decode()


def test_trop_de_fichiers_message_clair_et_limite_affichee(client_awa, settings):
    settings.DATA_UPLOAD_MAX_NUMBER_FILES = 2
    assert "2 fichiers au maximum par envoi" in client_awa.get("/imports/nouveau/").content.decode()
    banque = (DONNEES / "banque.csv").read_bytes()
    reponse = envoyer(client_awa, *[(f"{i}.csv", banque) for i in range(3)])
    page = reponse.content.decode()
    assert reponse.status_code == 400 and "Trop de fichiers" in page and "2 fichiers au maximum" in page
    assert not Import.objects.exists()
    assert envoyer(client_awa, *[(f"{i}.csv", banque) for i in range(2)]).status_code == 200  # la limite est permise


def test_import_d_un_autre_introuvable(client_awa, awa, moussa):
    importer(awa, "banque.csv")
    importer_releve(moussa, "secret_moussa.csv", EXEMPLE.read_bytes())
    a_moi, a_lui = Import.objects.pour(awa).get(), Import.objects.pour(moussa).get()
    assert client_awa.get(f"/imports/{a_moi.id}/").status_code == 200
    assert client_awa.get(f"/imports/{a_lui.id}/").status_code == 404
    liste = client_awa.get("/imports/").content.decode()
    assert "banque.csv" in liste and "secret_moussa.csv" not in liste


@pytest.mark.parametrize("adresse", ["/imports/", "/imports/nouveau/", "/imports/1/"])
def test_pages_d_import_privees(client, adresse):
    assert client.get(adresse).url == f"/connexion/?next={adresse}"


# --- Performance


def test_1000_lignes_en_moins_de_10_secondes(client_awa, awa):
    contenu = releve_wave(1000)
    debut = time.perf_counter()
    envoyer(client_awa, ("w.csv", contenu))
    duree = time.perf_counter() - debut
    assert Transaction.objects.pour(awa).count() == 1000
    assert duree < 10  # exigence du cahier ; mesuré bien en dessous
    print(f"1 000 lignes importées en {duree:.2f} s")


def test_nombre_de_requetes_independant_du_nombre_de_lignes(awa, django_assert_max_num_queries):
    with django_assert_max_num_queries(8):
        importer_releve(awa, "w.csv", releve_wave(1000))
