"""Tests du lab 8 (gestionnaires de contexte). Lancer : python -m unittest -v"""

import csv
import tempfile
import unittest
from pathlib import Path

from exercice1_fichiers_temporaires import (
    TempFileWriter,
    ecrire_dans_plusieurs_fichiers,
    temp_file,
)
from exercice2_connexion import ConnectionManager, tache_avec_log, tache_en_erreur
from exercice3_batch import BatchProcessor, ErreurTraitementLot, Journal


class AvecDossierTemporaire(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dossier = Path(self._tmp.name)


class TestExercice1(AvecDossierTemporaire):
    def test_temp_file_writer_supprime_le_fichier(self):
        chemin = self.dossier / "temp.txt"
        with TempFileWriter(chemin) as f:
            f.write("Contenu temporaire\n")
            f.flush()
            self.assertTrue(chemin.exists())
        self.assertTrue(f.closed)
        self.assertFalse(chemin.exists())

    def test_temp_file_writer_nettoie_en_cas_d_erreur(self):
        chemin = self.dossier / "temp.txt"
        with self.assertRaises(RuntimeError):
            with TempFileWriter(chemin) as f:
                f.write("x")
                raise RuntimeError("boom")
        self.assertTrue(f.closed)
        self.assertFalse(chemin.exists())

    def test_temp_file_contextmanager(self):
        chemin = self.dossier / "temp.txt"
        with temp_file(chemin) as f:
            f.write("Autre test\n")
            f.flush()
            self.assertTrue(chemin.exists())
        self.assertTrue(f.closed)
        self.assertFalse(chemin.exists())

    def test_temp_file_contextmanager_en_cas_d_erreur(self):
        chemin = self.dossier / "temp.txt"
        with self.assertRaises(ValueError):
            with temp_file(chemin) as f:
                raise ValueError("boom")
        self.assertTrue(f.closed)
        self.assertFalse(chemin.exists())

    def test_exitstack_ferme_tous_les_fichiers(self):
        chemins = [self.dossier / n for n in ("a.txt", "b.txt", "c.txt")]
        fichiers = ecrire_dans_plusieurs_fichiers(chemins)
        self.assertTrue(all(f.closed for f in fichiers))
        for chemin in chemins:
            self.assertEqual(chemin.read_text(encoding="utf-8"), "test\n")

    def test_exitstack_ferme_les_fichiers_deja_ouverts_si_un_echec(self):
        chemins = [
            self.dossier / "a.txt",
            self.dossier / "dossier_inexistant" / "b.txt",  # ouverture impossible
        ]
        with self.assertRaises(OSError):
            ecrire_dans_plusieurs_fichiers(chemins)
        # a.txt a été ouvert puis fermé par ExitStack : on peut le supprimer
        # (sous Windows, cela échouerait si le fichier restait ouvert).
        (self.dossier / "a.txt").unlink()


class TestExercice2(AvecDossierTemporaire):
    def test_connexion_et_deconnexion_tracees(self):
        traces = []
        conn = ConnectionManager("Serveur X", sortie=traces.append)
        with conn as c:
            self.assertIs(c, conn)
            self.assertTrue(conn.connecte)
        self.assertFalse(conn.connecte)
        self.assertEqual(len(traces), 2)
        self.assertIn("Connexion à Serveur X établie.", traces[0])
        self.assertIn("Déconnexion de Serveur X.", traces[1])

    def test_erreur_tracee_et_propagee(self):
        traces = []
        with self.assertRaises(RuntimeError):
            with ConnectionManager("Base Y", sortie=traces.append):
                raise RuntimeError("oups")
        self.assertEqual(traces[-1], "Erreur détectée : RuntimeError — oups")

    def test_tache_avec_log(self):
        chemin = self.dossier / "log.txt"
        traces = []
        log, conn = tache_avec_log(chemin, "Serveur X", sortie=traces.append)
        self.assertTrue(log.closed)
        self.assertFalse(conn.connecte)
        contenu = chemin.read_text(encoding="utf-8")
        self.assertIn("Tâche effectuée sur Serveur X", contenu)
        self.assertEqual(len(traces), 2)

    def test_tache_en_erreur_ferme_les_deux_ressources(self):
        chemin = self.dossier / "log.txt"
        traces = []
        with self.assertRaises(RuntimeError) as ctx:
            tache_en_erreur(chemin, "Base Y", sortie=traces.append)
        ressources = ctx.exception.ressources
        self.assertTrue(ressources["log"].closed)
        self.assertFalse(ressources["conn"].connecte)
        self.assertIn("Erreur détectée : RuntimeError — Erreur de traitement", traces)


class TestExercice3(AvecDossierTemporaire):
    def creer_csv(self, lignes, nom="ops.csv"):
        chemin = self.dossier / nom
        with open(chemin, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(lignes)
        return chemin

    def test_traitement_normal_et_journal(self):
        chemin_csv = self.creer_csv(
            [["addition", "2", "3"], ["multiplication", "4", "5"], ["majuscule", "ok"]]
        )
        journal = self.dossier / "journal.log"
        with BatchProcessor(chemin_csv, journal) as lot:
            resultats = lot.traiter()
        self.assertEqual(resultats, [5.0, 20.0, "OK"])
        self.assertTrue(lot.f_csv.closed)
        self.assertTrue(lot.journal.f.closed)
        texte = journal.read_text(encoding="utf-8")
        self.assertIn("Début du traitement", texte)
        self.assertIn("Ligne 3 : fin (résultat : OK)", texte)
        self.assertIn("Fin du traitement : 3 réussie(s), 0 erreur(s)", texte)

    def test_lignes_vides_ignorees(self):
        chemin_csv = self.creer_csv([["addition", "1", "1"], [], ["addition", "2", "2"]])
        with BatchProcessor(chemin_csv, self.dossier / "j.log") as lot:
            self.assertEqual(lot.traiter(), [2.0, 4.0])

    def test_erreur_arrete_le_traitement_mais_ferme_les_fichiers(self):
        chemin_csv = self.creer_csv([["addition", "1", "1"], ["inconnue"], ["addition", "9"]])
        journal = self.dossier / "journal.log"
        with self.assertRaises(ErreurTraitementLot):
            with BatchProcessor(chemin_csv, journal) as lot:
                lot.traiter()
        self.assertTrue(lot.f_csv.closed)
        self.assertTrue(lot.journal.f.closed)
        texte = journal.read_text(encoding="utf-8")
        self.assertIn("Ligne 2 : erreur", texte)
        self.assertIn("Traitement interrompu", texte)
        self.assertNotIn("Ligne 3", texte)

    def test_continuer_sur_erreur(self):
        chemin_csv = self.creer_csv([["addition", "1", "1"], ["inconnue"], ["addition", "2", "2"]])
        with BatchProcessor(chemin_csv, self.dossier / "j.log") as lot:
            resultats = lot.traiter(continuer_sur_erreur=True)
        self.assertEqual(resultats, [2.0, 4.0])
        self.assertEqual(len(lot.erreurs), 1)
        self.assertEqual(lot.erreurs[0][0], 2)

    def test_exception_dans_le_bloc_with_ferme_les_fichiers(self):
        chemin_csv = self.creer_csv([["addition", "1", "1"]])
        with self.assertRaises(KeyError):
            with BatchProcessor(chemin_csv, self.dossier / "j.log") as lot:
                raise KeyError("dans le bloc")
        self.assertTrue(lot.f_csv.closed)
        self.assertTrue(lot.journal.f.closed)

    def test_csv_introuvable_ferme_le_journal(self):
        journal = self.dossier / "journal.log"
        lot = BatchProcessor(self.dossier / "absent.csv", journal)
        with self.assertRaises(ErreurTraitementLot):
            with lot:
                pass
        self.assertTrue(lot.journal.f.closed)

    def test_journal_impossible_a_ouvrir(self):
        chemin_csv = self.creer_csv([["addition", "1", "1"]])
        lot = BatchProcessor(chemin_csv, self.dossier / "dossier_inexistant" / "j.log")
        with self.assertRaises(ErreurTraitementLot):
            with lot:
                pass

    def test_journal_ferme_a_la_sortie(self):
        with Journal(self.dossier / "j.log") as j:
            j.ecrire("test")
        self.assertTrue(j.f.closed)
        with self.assertRaises(ErreurTraitementLot):
            j.ecrire("trop tard")


if __name__ == "__main__":
    unittest.main()
