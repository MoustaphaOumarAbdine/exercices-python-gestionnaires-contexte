# Exercices Python — Lab 8 : gestionnaires de contexte

Trois exercices sur les gestionnaires de contexte (`with`), `__enter__` / `__exit__` et le module `contextlib`.

## Contenu

| Fichier | Contenu |
|---|---|
| `exercice1_fichiers_temporaires.py` | `TempFileWriter` (classe), `temp_file` (`@contextmanager`), plusieurs fichiers avec `ExitStack` |
| `exercice2_connexion.py` | `ConnectionManager`, composition fichier de logs + connexion avec `ExitStack`, simulation d'erreur |
| `exercice3_batch.py` | `BatchProcessor` : lecture d'un CSV d'opérations, journal `journal.log`, fermeture garantie |
| `operations.csv` | CSV d'exemple (traitement normal) |
| `operations_erreur.csv` | CSV d'exemple contenant une opération inconnue |
| `test_gestionnaires.py` | Tests `unittest` des trois exercices |

## Utilisation

Python 3.9 ou plus récent, aucune dépendance externe.

```bash
python exercice1_fichiers_temporaires.py
python exercice2_connexion.py
python exercice3_batch.py
python -m unittest -v
```

Les scripts créent `log.txt` et `journal.log` (ignorés par git).

## Points notables

- Les `__exit__` retournent `False` : les exceptions ne sont jamais avalées, elles sont propagées après le nettoyage.
- `ExitStack` ferme les ressources dans l'ordre inverse de leur ouverture, même si une ouverture ultérieure échoue.
- Exercice 2 : le code de l'énoncé contenait un retour à la ligne littéral dans un f-string (erreur de syntaxe) ; il est remplacé par `\n`.
- Exercice 3 : si `__enter__` échoue (CSV introuvable), Python n'appelle pas `__exit__` ; `BatchProcessor.__enter__` referme donc lui-même le journal déjà ouvert. Les erreurs de lecture, d'écriture et de traitement sont regroupées dans `ErreurTraitementLot`.
- `BatchProcessor.traiter(continuer_sur_erreur=True)` journalise les lignes en erreur et continue ; par défaut, la première erreur arrête le traitement.

Format du CSV de l'exercice 3 (sans en-tête) : `addition,2,3`, `multiplication,4,5`, `majuscule,bonjour`, `afficher,Hello`.
