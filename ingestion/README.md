# Ingestion CSV → SQLite (PHP 8.2)

Responsable : **NikolasWoloszyn**. Cette partie lit les CSV quotidiens, les valide, supprime les données
personnelles (RGPD), agrège les ventes puis alimente `data/magasins.db`. Le contrat d'interface
(schéma, noms de colonnes) est dans [`../CONTRAT.md`](../CONTRAT.md).

Sous Windows, PHP n'est pas dans le PATH : remplacer `php` par `C:\xampp\php\php.exe`.
Toutes les commandes se lancent depuis la racine du projet.

```bash
php ingestion/generer_csv_exemple.php --jours=60            # CSV d'exemple dans data/csv (déterministe)
php ingestion/import_csv.php                                # importe data/csv dans data/magasins.db
php ingestion/import_csv.php --fichier=data/csv/ventes_2026-12-05.csv --archiver
```

Options de l'import : `--dossier=`, `--fichier=`, `--db=` (sinon `DASHBOARD_DB`, sinon `data/magasins.db`),
`--archiver` (déplace les fichiers ok/partiel dans `<dossier>/traites/`), `--aide`.
Code retour : 0 = tout importé, 1 = au moins un fichier rejeté, 2 = mauvaise utilisation.

## Page d'upload (ajout quotidien par un non-technicien)

```powershell
$env:IMPORT_TOKEN = "un-jeton-long-et-secret"
C:\xampp\php\php.exe -S 127.0.0.1:8080 -t ingestion/public
```

Ouvrir http://127.0.0.1:8080, saisir le jeton et choisir le fichier (5 Mo max, nom conforme au contrat).
Le fichier est enregistré dans `data/uploads/` puis importé. Sans `IMPORT_TOKEN`, les envois sont refusés.

## Règles appliquées

| Étape | Règle |
|---|---|
| Type | déduit du nom : `magasins.csv`, `produits.csv`, `ventes_AAAA-MM-JJ.csv`, `stocks_…`, `energie_…` |
| Lecture | séparateur `,` ou `;` détecté, BOM UTF-8 et fichiers Excel Windows-1252 acceptés, virgule décimale acceptée |
| En-têtes | minuscules, sans accents, espaces → `_`, puis alias (`config.php`) |
| RGPD | liste blanche par type (`COLONNES_PAR_TYPE`) : toute autre colonne (ex. `carte_fidelite`) est ignorée et listée dans `imports.colonnes_supprimees` |
| Validation | ligne invalide rejetée et comptée, le fichier continue ; colonne obligatoire manquante → fichier `rejete` |
| Ventes | agrégées par (date, heure, magasin, produit) : somme des quantités, prix moyen pondéré ; `frequentation` = tickets distincts par heure |
| Idempotence | UPSERT partout ; pour les ventes, les journées (date, magasin) du fichier sont effacées puis réécrites |
| Journal | une ligne par fichier dans `imports` (`ok` / `partiel` / `rejete`) |

Statut : `ok` = aucune ligne rejetée ; `partiel` = des lignes rejetées ; `rejete` = colonne manquante,
nom de fichier inconnu, fichier vide/illisible, ou aucune ligne valide.

## Fichiers

- `config.php` : chemins, taille max d'upload, liste blanche RGPD, alias d'en-têtes.
- `schema.sql` : schéma SQLite du contrat (le PHP ne touche jamais à `utilisateurs`).
- `src/Database.php` (ouverture WAL + clés étrangères),
  `src/Importer.php` (validation, agrégation, UPSERT, journal).
- `import_csv.php` (CLI), `generer_csv_exemple.php` (données d'exemple), `public/index.php` (upload).

Données d'exemple : 3 magasins (Pau, Bayonne, Tarbes), 20 produits en 4 catégories. Tarbes a des équipements
anciens (×1,35 kWh/m²), d'où une rentabilité après énergie plus faible. Cinq lignes invalides sont injectées
volontairement (quantité négative, produit 999, dates invalides) pour montrer la validation.
