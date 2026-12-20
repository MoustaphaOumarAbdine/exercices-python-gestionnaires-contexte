"""Lab 8 - Exercice 2 : connexion simulée + journal de log, composés avec ExitStack."""

from contextlib import ExitStack
from datetime import datetime


# ---------------------------------------------------------------------------
# Partie 1 - ConnectionManager
# ---------------------------------------------------------------------------
class ConnectionManager:
    """Simule une connexion à un service, avec trace de log à l'entrée et à la sortie.

    `sortie` est la fonction utilisée pour écrire les traces (`print` par défaut) ;
    elle permet de capturer les messages dans les tests.
    """

    def __init__(self, service_name, sortie=print):
        self.service_name = service_name
        self.sortie = sortie
        self.connecte = False

    def __enter__(self):
        self.connecte = True
        self.sortie(f"[{datetime.now()}] Connexion à {self.service_name} établie.")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        # La déconnexion a lieu dans tous les cas, erreur comprise.
        self.connecte = False
        self.sortie(f"[{datetime.now()}] Déconnexion de {self.service_name}.")
        if exc_type:
            self.sortie(f"Erreur détectée : {exc_type.__name__} — {exc_value}")
        # None : l'exception n'est pas supprimée, elle continue de se propager.
        return False


# ---------------------------------------------------------------------------
# Partie 2 - Composition : fichier de logs + connexion
# ---------------------------------------------------------------------------
def tache_avec_log(chemin_log="log.txt", service="Serveur X", sortie=print):
    """Ouvre le fichier de logs et la connexion, puis journalise une tâche."""
    with ExitStack() as stack:
        log = stack.enter_context(open(chemin_log, "a", encoding="utf-8"))
        conn = stack.enter_context(ConnectionManager(service, sortie=sortie))
        log.write(f"[{datetime.now()}] Tâche effectuée sur {conn.service_name}\n")
    return log, conn


# ---------------------------------------------------------------------------
# Partie 3 - Simulation d'erreur
# ---------------------------------------------------------------------------
def tache_en_erreur(chemin_log="log.txt", service="Base Y", sortie=print):
    """Lève une RuntimeError dans le bloc.

    `ExitStack` ferme les ressources dans l'ordre inverse de leur ouverture :
    d'abord la connexion, puis le fichier de logs. L'exception est ensuite
    propagée à l'appelant, qui reçoit aussi les deux ressources via `ressources`.
    """
    ressources = {}
    with ExitStack() as stack:
        ressources["log"] = stack.enter_context(open(chemin_log, "a", encoding="utf-8"))
        ressources["conn"] = stack.enter_context(
            ConnectionManager(service, sortie=sortie)
        )
        try:
            raise RuntimeError("Erreur de traitement")
        except RuntimeError as exc:
            exc.ressources = ressources  # pour inspecter l'état après fermeture
            raise


if __name__ == "__main__":
    print("--- Partie 2 : tâche normale ---")
    log, conn = tache_avec_log()
    print("Fichier de logs fermé :", log.closed)
    print("Connexion active :", conn.connecte)

    print("--- Partie 3 : tâche en erreur ---")
    try:
        tache_en_erreur()
    except RuntimeError as exc:
        print("Exception reçue par l'appelant :", exc)
        print("Fichier de logs fermé :", exc.ressources["log"].closed)
        print("Connexion active :", exc.ressources["conn"].connecte)
