# Market+ · Pilotage multi-sites (VCOD — Groupe 3)

Tableau de bord pour comparer les ventes et la consommation d'énergie des magasins Market+,
évaluer leur rentabilité énergétique et suivre les tendances de ventes.

> **État : squelette.** La connexion et l'onglet Synthèse (CA, marge, courbe du CA) fonctionnent ;
> tout le reste est à développer. Les fonctions à écrire sont marquées `TODO` dans leur docstring.
> Les noms de colonnes et les signatures à respecter sont dans [CONTRAT.md](CONTRAT.md).

## Qui fait quoi

| Membre | Partie | Techno | Dossier |
|---|---|---|---|
| Nikolas W (NikolasWoloszyn) | CSV → base de données | PHP 8 (PDO SQLite) | `ingestion/` |
| Mathis B (xiste333) | Fonctionnalités / backend | Python : streamlit, pandas, numpy | `backend/`, `app.py` |
| Mickael | Interface / graphiques | Python : matplotlib, seaborn | `frontend/` |

## Démarrer

```powershell
pip install -r requirements.txt
C:\xampp\php\php.exe ingestion/charger_sql.php
python -m streamlit run app.py
```

`charger_sql.php` remplit `data/magasins.db` avec 30 jours de données fictives (3 magasins, 20 produits).

Comptes de démonstration : `admin` / `Admin2026!`, `direction` / `Direction2026!`, `magasin.pau` / `Magasin2026!`.

## Tâches

### Nikolas — ingestion (PHP)
- [ ] Importer `ventes_AAAA-MM-JJ.csv` : agréger les tickets par (date, heure, magasin, produit) et compter les tickets dans `frequentation`
- [ ] Importer `stocks_…csv` et `energie_…csv` (séparateur `;`, en-têtes `id_magasin`, `conso_kwh`, `cout`)
- [ ] Valider chaque ligne (dates, heures 0–23, quantités, magasin/produit existants) et compter les rejets
- [ ] RGPD : ne garder que les colonnes de la liste blanche (supprimer `carte_fidelite`)
- [ ] Réimporter un fichier ne doit pas créer de doublons
- [ ] Journaliser chaque import dans la table `imports`
- [ ] Script générateur de CSV d'exemple et page web d'upload

### Mathis — backend (Python)
- [ ] `db.py` : `charger_frequentation`, `charger_energie`, `charger_stocks`
- [ ] `kpis.py` : panier moyen, énergie, CA/kWh, marge après énergie, évolutions vs période précédente
- [ ] `kpis.py` : CA par heure, par catégorie, top produits, alertes de stock, rentabilité par magasin, tendance (numpy.polyfit)
- [ ] `auth.py` : création / modification / suppression de comptes ; page d'administration
- [ ] `app.py` : filtre magasins pour le siège, onglets Ventes / Stocks / Énergie
- [ ] Tests unitaires

### Mickael — interface (Python)
- [ ] Une couleur fixe par magasin dans tous les graphiques, axes en euros
- [ ] Graphiques : CA par heure, heatmap jour × heure, top produits, catégories, stocks, énergie 24 h, CA vs kWh, rentabilité
- [ ] Vues des onglets Ventes, Stocks, Énergie avec des phrases d'aide à la décision
- [ ] CSS : cartes KPI, en-tête, thème `.streamlit/config.toml`

## Contraintes du sujet

- Un tableau de bord par magasin + accès siège ; **un magasin ne voit que ses données** (`backend/permissions.py`)
- Données issues de CSV exportés chaque nuit, import automatique ou manuel
- Prototype limité à 3 magasins, indicateurs ventes + énergie
- Anonymisation : aucune donnée client stockée
