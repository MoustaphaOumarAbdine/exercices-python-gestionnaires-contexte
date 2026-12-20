"""Lab 8 - Exercice 3 : BatchProcessor.

Lit un fichier CSV d'opérations (une par ligne), exécute chaque opération et
journalise le début et la fin des traitements dans `journal.log`.
Seules les bibliothèques `datetime` et `csv` sont utilisées : les gestionnaires
sont écrits à la main avec `__enter__` / `__exit__` (pas besoin de `contextlib`).

Format du CSV (sans en-tête), une opération par ligne :
    addition,2,3
    multiplication,4,5
    majuscule,bonjour
    afficher,Hello
"""

import csv
from datetime import datetime


class ErreurTraitementLot(Exception):
    """Erreur de lecture, d'écriture ou de traitement dans un `BatchProcessor`."""


# ---------------------------------------------------------------------------
# Journal : gestionnaire de contexte pour journal.log
# ---------------------------------------------------------------------------
class Journal:
    """Fichier de journal horodaté, ouvert en ajout et fermé à la sortie."""

    def __init__(self, chemin="journal.log"):
        self.chemin = chemin
        self.f = None

    def __enter__(self):
        try:
            self.f = open(self.chemin, "a", encoding="utf-8")
        except OSError as exc:
            raise ErreurTraitementLot(
                f"Impossible d'ouvrir le journal '{self.chemin}' : {exc}"
            ) from exc
        return self

    def ecrire(self, message):
        try:
            self.f.write(f"[{datetime.now()}] {message}\n")
            self.f.flush()
        except (OSError, ValueError) as exc:
            raise ErreurTraitementLot(
                f"Impossible d'écrire dans le journal '{self.chemin}' : {exc}"
            ) from exc

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.f is not None:
            self.f.close()
        return False


# ---------------------------------------------------------------------------
# Traitement simulé d'une ligne
# ---------------------------------------------------------------------------
def executer_operation(ligne):
    """Exécute une opération décrite par une ligne CSV (liste de champs)."""
    if not ligne:
        raise ValueError("ligne vide")
    nom, *args = [champ.strip() for champ in ligne]
    if nom == "addition":
        return sum(float(a) for a in args)
    if nom == "multiplication":
        resultat = 1.0
        for a in args:
            resultat *= float(a)
        return resultat
    if nom == "majuscule":
        return " ".join(args).upper()
    if nom == "afficher":
        texte = " ".join(args)
        print(texte)
        return texte
    raise ValueError(f"opération inconnue : '{nom}'")


# ---------------------------------------------------------------------------
# BatchProcessor
# ---------------------------------------------------------------------------
class BatchProcessor:
    """Ouvre un CSV d'opérations et un journal ; garantit leur fermeture."""

    def __init__(self, chemin_csv, chemin_journal="journal.log", operation=None):
        self.chemin_csv = chemin_csv
        self.chemin_journal = chemin_journal
        self.operation = operation or executer_operation
        self.journal = None
        self.f_csv = None
        self.lecteur = None
        self.resultats = []
        self.erreurs = []

    def __enter__(self):
        self.journal = Journal(self.chemin_journal)
        self.journal.__enter__()  # peut lever ErreurTraitementLot
        try:
            try:
                self.f_csv = open(self.chemin_csv, "r", newline="", encoding="utf-8")
            except OSError as exc:
                raise ErreurTraitementLot(
                    f"Impossible d'ouvrir le CSV '{self.chemin_csv}' : {exc}"
                ) from exc
            self.lecteur = csv.reader(self.f_csv)
            self.journal.ecrire(f"Début du traitement de '{self.chemin_csv}'")
        except BaseException:
            # __exit__ n'est pas appelé si __enter__ échoue : on ferme à la main
            # ce qui a déjà été ouvert (ici le journal) avant de propager l'erreur.
            if self.f_csv is not None:
                self.f_csv.close()
            self.journal.__exit__(None, None, None)
            raise
        return self

    def traiter(self, continuer_sur_erreur=False):
        """Traite chaque ligne du CSV et retourne la liste des résultats.

        Par défaut, la première erreur arrête le traitement (l'exception est
        propagée, mais les fichiers sont fermés par `__exit__`). Avec
        `continuer_sur_erreur=True`, l'erreur est journalisée et on passe à la suite.
        """
        try:
            for numero, ligne in enumerate(self.lecteur, start=1):
                if not ligne:
                    continue  # ligne vide ignorée
                self.journal.ecrire(f"Ligne {numero} : début ({','.join(ligne)})")
                try:
                    resultat = self.operation(ligne)
                except (ValueError, ArithmeticError) as exc:
                    self.erreurs.append((numero, str(exc)))
                    self.journal.ecrire(f"Ligne {numero} : erreur ({exc})")
                    if not continuer_sur_erreur:
                        raise ErreurTraitementLot(
                            f"Échec à la ligne {numero} : {exc}"
                        ) from exc
                    continue
                self.resultats.append(resultat)
                self.journal.ecrire(f"Ligne {numero} : fin (résultat : {resultat})")
        except csv.Error as exc:
            raise ErreurTraitementLot(f"Erreur de lecture du CSV : {exc}") from exc
        except OSError as exc:
            raise ErreurTraitementLot(f"Erreur d'entrée/sortie : {exc}") from exc
        return self.resultats

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is None:
                self.journal.ecrire(
                    f"Fin du traitement : {len(self.resultats)} réussie(s), "
                    f"{len(self.erreurs)} erreur(s)"
                )
            else:
                self.journal.ecrire(
                    f"Traitement interrompu : {exc_type.__name__} — {exc_val}"
                )
        except ErreurTraitementLot:
            pass  # le journal est inutilisable : on ne masque pas l'erreur d'origine
        finally:
            # Les deux fichiers sont toujours fermés, quoi qu'il arrive.
            try:
                self.f_csv.close()
            finally:
                self.journal.__exit__(exc_type, exc_val, exc_tb)
        return False  # les exceptions ne sont jamais avalées


if __name__ == "__main__":
    print("--- Traitement normal ---")
    with BatchProcessor("operations.csv") as lot:
        print("Résultats :", lot.traiter())
    print("CSV fermé :", lot.f_csv.closed, "| journal fermé :", lot.journal.f.closed)

    print("--- Traitement avec une opération invalide ---")
    try:
        with BatchProcessor("operations_erreur.csv") as lot:
            lot.traiter()
    except ErreurTraitementLot as exc:
        print("Erreur :", exc)
    print("CSV fermé :", lot.f_csv.closed, "| journal fermé :", lot.journal.f.closed)

    print("--- Contenu de journal.log ---")
    with open("journal.log", encoding="utf-8") as j:
        print(j.read(), end="")
