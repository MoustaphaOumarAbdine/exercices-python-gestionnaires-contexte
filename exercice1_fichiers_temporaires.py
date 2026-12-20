"""Lab 8 - Exercice 1 : gestionnaires de contexte et fichiers temporaires.

Trois façons de garantir qu'une ressource est nettoyée à la sortie d'un bloc `with` :
1. une classe avec `__enter__` / `__exit__`,
2. un générateur décoré avec `contextlib.contextmanager`,
3. `contextlib.ExitStack` pour plusieurs ressources à la fois.
"""

import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path


# ---------------------------------------------------------------------------
# Partie 1 - Gestion manuelle avec __enter__ et __exit__
# ---------------------------------------------------------------------------
class TempFileWriter:
    """Écrit dans un fichier temporaire, supprimé à la sortie du bloc `with`."""

    def __init__(self, chemin="temp.txt"):
        self.filepath = Path(chemin)
        self.f = None

    def __enter__(self):
        self.f = self.filepath.open("w", encoding="utf-8")
        return self.f

    def __exit__(self, exc_type, exc_val, exc_tb):
        # Le fichier est fermé puis supprimé, qu'il y ait eu une erreur ou non.
        try:
            self.f.close()
        finally:
            self.filepath.unlink(missing_ok=True)
        # Retourner None (falsy) : une éventuelle exception n'est pas avalée.
        return False


# ---------------------------------------------------------------------------
# Partie 2 - Version avec contextlib.contextmanager
# ---------------------------------------------------------------------------
@contextmanager
def temp_file(chemin="temp.txt"):
    """Même comportement que `TempFileWriter`, écrit sous forme de générateur."""
    path = Path(chemin)
    f = path.open("w", encoding="utf-8")
    try:
        yield f
    finally:
        try:
            f.close()
        finally:
            path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Partie 3 - Plusieurs ressources avec ExitStack
# ---------------------------------------------------------------------------
def ecrire_dans_plusieurs_fichiers(chemins, contenu="test\n"):
    """Ouvre tous les fichiers de `chemins`, y écrit `contenu`, puis les ferme tous.

    Si l'ouverture du 2e ou 3e fichier échoue, ou si une écriture échoue,
    `ExitStack` ferme quand même les fichiers déjà ouverts.
    Retourne la liste des objets fichiers (tous fermés) pour pouvoir les vérifier.
    """
    with ExitStack() as stack:
        fichiers = [
            stack.enter_context(open(p, "w", encoding="utf-8")) for p in chemins
        ]
        for f in fichiers:
            f.write(contenu)
    return fichiers


if __name__ == "__main__":
    print("--- Partie 1 : TempFileWriter ---")
    with TempFileWriter() as f:
        f.write("Contenu temporaire\n")
        print("Dans le bloc, temp.txt existe :", Path("temp.txt").exists())
    print("Après le bloc, temp.txt existe :", Path("temp.txt").exists())

    print("--- Partie 2 : contextmanager ---")
    with temp_file() as f:
        f.write("Autre test\n")
        print("Dans le bloc, temp.txt existe :", Path("temp.txt").exists())
    print("Après le bloc, temp.txt existe :", Path("temp.txt").exists())

    print("--- Partie 3 : ExitStack ---")
    with tempfile.TemporaryDirectory() as dossier:
        chemins = [Path(dossier) / nom for nom in ("a.txt", "b.txt", "c.txt")]
        fichiers = ecrire_dans_plusieurs_fichiers(chemins)
        print("Tous fermés :", all(f.closed for f in fichiers))
        print("Contenu de a.txt :", repr(chemins[0].read_text(encoding="utf-8")))
