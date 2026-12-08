# Tableau de bord multi-magasins — ventes, stocks et énergie

Projet étudiant réalisé à trois. Le tableau de bord aide la direction d'une petite enseigne
(3 magasins d'exemple : Pau, Bayonne, Tarbes) à **comprendre la rentabilité de chaque magasin**
en croisant trois sources quotidiennes : les ventes des caisses, les inventaires de stock et
les relevés de consommation électrique.

## Présentation (analyse des besoins)

| Besoin exprimé | Réponse du tableau de bord |
|---|---|
| Savoir quel magasin est vraiment rentable | Marge brute, coût de l'énergie et **marge après énergie** par magasin, CA par m² et par kWh |
| Suivre l'activité au jour le jour | CA par jour avec tendance (régression linéaire) et projection à 7 jours, comparaison avec la période précédente |
| Adapter les horaires et les effectifs | CA moyen par heure et carte jour × heure des créneaux forts et creux |
| Éviter les ruptures | Alertes de stock (rupture, sous le seuil, couverture < 3 jours) triées par gravité |
| Réduire la facture d'électricité | Profil de consommation sur 24 h, part de la nuit, lien CA / consommation (corrélation) |
| Donner à chacun la bonne information | 3 rôles : **employé** (son magasin, son domaine), **dirigeant** (tout), **admin** (tout + comptes) |
| Respecter le RGPD | **Aucune donnée client** : les colonnes personnelles des CSV sont supprimées à l'import |
| Alimenter le tableau sans compétence technique | Import quotidien planifié, ou page web d'envoi d'un fichier CSV |

Le contrat d'interface entre les trois parties (schéma SQLite, colonnes, signatures) est dans
[`CONTRAT.md`](CONTRAT.md) : c'est la référence commune.

## Architecture

```
  Caisses, inventaires, compteurs électriques
        │  CSV quotidiens : ventes_AAAA-MM-JJ.csv, stocks_AAAA-MM-JJ.csv, energie_AAAA-MM-JJ.csv
        │  (+ référentiels magasins.csv et produits.csv)
        ▼
 ┌──────────────────────────────────────┐        ┌───────────────────────────────┐
 │ ingestion/            PHP 8.2 (PDO)  │◄───────│ ingestion/public/index.php    │
 │ import_csv.php (CLI, tâche planifiée)│        │ page d'envoi (IMPORT_TOKEN)   │
 │ validation · liste blanche RGPD ·    │        └───────────────────────────────┘
 │ agrégation horaire · UPSERT · journal│
 └──────────────────┬───────────────────┘
                    │ écrit les tables de données (mode WAL)
                    ▼
 ┌──────────────────────────────────────┐
 │ data/magasins.db           SQLite    │  magasins, produits, ventes, frequentation,
 │                                      │  stocks, energie, imports  +  utilisateurs
 └──────────────────┬───────────────────┘
                    │ lit (requêtes paramétrées) ; n'écrit que dans « utilisateurs »
                    ▼
 ┌──────────────────────────────────────┐
 │ backend/ + app.py   Python           │  connexion (PBKDF2), droits par rôle,
 │ streamlit · pandas · numpy           │  requêtes, KPI, cache d'une heure
 └──────────────────┬───────────────────┘
                    │ DataFrame / dict déjà filtrés selon les droits
                    ▼
 ┌──────────────────────────────────────┐
 │ frontend/           Python           │  graphiques, thème, cartes KPI,
 │ matplotlib · seaborn                 │  phrases d'aide à la décision
 └──────────────────┬───────────────────┘
                    ▼
           Navigateur (Streamlit)
```

Règles transverses : le frontend ne lit jamais la base ; le backend n'écrit que dans la table
`utilisateurs` ; le PHP ne touche jamais à `utilisateurs`.

## Qui fait quoi

| Membre (GitHub) | Partie | Technologies | Dossiers / fichiers |
|---|---|---|---|
| **NikolasWoloszyn** | Ingestion CSV → base de données | PHP 8.2, PDO SQLite | `ingestion/` |
| **xiste333** | Fonctionnalités / backend | Python : streamlit, pandas, numpy | `backend/`, `app.py`, `requirements.txt` |
| **mikael** | Interface / frontend | Python : matplotlib, seaborn (rendu dans Streamlit) | `frontend/`, `.streamlit/config.toml` |

Arborescence :

```
app.py                 point d'entrée Streamlit (connexion, barre latérale, onglets)
CONTRAT.md             contrat d'interface entre les 3 parties
requirements.txt       dépendances Python
backend/               config, db (lecture), kpis, auth, permissions, administration
frontend/              theme, charts (graphiques), views (pages)
ingestion/             import_csv.php, generer_csv_exemple.php, schema.sql, src/, public/
data/                  magasins.db et csv/ (générés, ignorés par git)
```

## Installation

Prérequis : **Python 3.10 ou plus** (testé avec 3.13) et **PHP 8.2** avec l'extension `pdo_sqlite`
(fournie par XAMPP). Sur la machine de développement, PHP n'est pas dans le PATH : on l'appelle
par son chemin complet `C:\xampp\php\php.exe`.

```powershell
cd C:\chemin\vers\le\projet
python -m pip install -r requirements.txt
```

## Démarrage pas à pas (PowerShell)

Toutes les commandes se lancent depuis la racine du projet.

```powershell
# 1. Générer 60 jours de CSV d'exemple dans data\csv (déterministe, jusqu'à hier)
C:\xampp\php\php.exe ingestion\generer_csv_exemple.php

# 2. Importer les CSV dans data\magasins.db (relançable : l'import est idempotent)
C:\xampp\php\php.exe ingestion\import_csv.php

# 3. Lancer le tableau de bord, puis ouvrir http://localhost:8501
python -m streamlit run app.py
```

Options utiles :

- `generer_csv_exemple.php --jours=90 --fin=2026-12-05` : autre durée ou autre dernier jour ;
- `import_csv.php --fichier=data\csv\ventes_2026-12-05.csv` : importer un seul fichier ;
- `import_csv.php --archiver` : déplacer les fichiers importés dans `data\csv\traites\` ;
- `import_csv.php --aide` : toutes les options. Code retour : 0 = tout importé, 1 = au moins un fichier rejeté, 2 = mauvaise utilisation ;
- variable `DASHBOARD_DB` : utiliser une autre base (un chemin relatif part de la racine du projet), pour le PHP comme pour Python.

L'import d'exemple affiche 5 fichiers « partiels » : ce sont 5 lignes invalides injectées exprès
(quantité négative, produit inconnu, dates invalides) pour montrer la validation.

Au premier lancement, `app.py` crée la table `utilisateurs` et les comptes de démonstration.
Si la base n'existe pas encore, la page explique quelles commandes d'import lancer.

## Comptes de démonstration

À changer dès la mise en service (onglet 🔐 Administration → réinitialiser le mot de passe).

| Identifiant | Mot de passe | Rôle | Magasin | Onglets visibles |
|---|---|---|---|---|
| `admin` | `Admin2026!` | admin | tous | Synthèse, Ventes, Stocks, Énergie, Administration |
| `direction` | `Direction2026!` | dirigeant | tous | Synthèse, Ventes, Stocks, Énergie |
| `vendeur.pau` | `Vendeur2026!` | employé | 1 – Pau Centre | Ventes |
| `logistique.bayonne` | `Logistique2026!` | employé | 2 – Bayonne Port | Stocks |
| `technique.tarbes` | `Technique2026!` | employé | 3 – Tarbes Arsenal | Énergie |

Les droits sont appliqués côté serveur à chaque exécution : un employé est toujours ramené à son
magasin et à son domaine.
Un employé du domaine énergie ne voit pas le chiffre d'affaires.

## Ce que montre chaque onglet

- **📊 Synthèse** : 10 cartes KPI (CA, marge, taux de marge, marge après énergie, panier moyen, tickets,
  articles, kWh, coût de l'énergie, CA par kWh) avec la variation par rapport à la période précédente,
  CA par jour avec tendance et projection, rentabilité par magasin.
- **🛒 Ventes** : CA par jour, CA moyen par heure, carte jour × heure, top 10 des produits, CA par catégorie.
- **📦 Stocks** : alertes (rupture, critique, couverture faible) au dernier inventaire de la période, stock par catégorie.
- **⚡ Énergie** : profil sur 24 h, consommation par jour, nuage CA / kWh et corrélation, efficacité par magasin.
- **🔐 Administration** : création, droits, activation, mot de passe et suppression des comptes ;
  historique des imports ; bouton « Recharger les données » qui vide le cache après un import.

Chaque onglet affiche un encadré « 💡 Points clés » : phrases calculées sur les données (meilleur
créneau, magasin à analyser en priorité, produits à réapprovisionner, etc.).

## Import quotidien planifié

Le principe : chaque jour, les nouveaux CSV sont déposés dans `data\csv\` puis `import_csv.php --archiver`
les importe et les range dans `data\csv\traites\`. Les fichiers rejetés restent dans `data\csv\` pour
être corrigés. Chaque import est journalisé dans la table `imports` (visible dans l'onglet Administration).
Le tableau de bord relit la base au plus tard une heure après (cache), ou tout de suite avec
« Recharger les données ».

### Windows : Planificateur de tâches

En PowerShell (une seule fois, adapter le chemin du projet) :

```powershell
$projet  = "C:\chemin\vers\le\projet"
$action  = New-ScheduledTaskAction -Execute "C:\xampp\php\php.exe" `
             -Argument "ingestion\import_csv.php --archiver" -WorkingDirectory $projet
$horaire = New-ScheduledTaskTrigger -Daily -At 6:00
Register-ScheduledTask -TaskName "Tableau de bord - import CSV" -Action $action -Trigger $horaire
```

Équivalent avec l'interface graphique : *Planificateur de tâches* → *Créer une tâche de base* →
« Tous les jours, 6:00 » → *Démarrer un programme* : programme `C:\xampp\php\php.exe`, arguments
`ingestion\import_csv.php --archiver`, « Commencer dans » : le dossier du projet.
Pour tester tout de suite : `Start-ScheduledTask -TaskName "Tableau de bord - import CSV"`.

### Linux / macOS : cron

```cron
# Tous les jours à 6 h : import des nouveaux CSV, journal dans data/logs/import.log
0 6 * * * cd /chemin/vers/le/projet && php ingestion/import_csv.php --archiver >> data/logs/import.log 2>&1
```

(Créer le dossier une fois : `mkdir -p data/logs`. Il est ignoré par git.)

## Page d'envoi d'un CSV (PHP)

Pour une personne non technicienne qui reçoit un fichier par jour :

```powershell
$env:IMPORT_TOKEN = "un-jeton-long-et-secret"
C:\xampp\php\php.exe -S 127.0.0.1:8080 -t ingestion\public
```

Ouvrir http://127.0.0.1:8080, saisir le jeton, choisir le fichier (5 Mo maximum, nom conforme :
`ventes_AAAA-MM-JJ.csv`, `stocks_AAAA-MM-JJ.csv`, `energie_AAAA-MM-JJ.csv`, `magasins.csv`, `produits.csv`).
Le fichier est enregistré dans `data\uploads\` puis importé ; le résultat et les 20 derniers imports
s'affichent. **Sans `IMPORT_TOKEN`, les envois sont refusés.** Le serveur intégré de PHP est un outil
de développement : en production, servir `ingestion/public/` avec Apache (XAMPP) en HTTPS.

## RGPD

- **Aucune donnée client** n'entre dans la base : pour chaque type de fichier, seule une **liste blanche**
  de colonnes est importée. Toute autre colonne (par exemple `carte_fidelite` ou `nom_client`) est ignorée
  et son nom est noté dans `imports.colonnes_supprimees`, pour la traçabilité.
- Les lignes de tickets sont **agrégées par heure, magasin et produit** ; la fréquentation est un simple
  nombre de tickets distincts par heure. Aucun suivi d'un client ou d'un panier n'est possible.
- Les seules données personnelles sont celles des **comptes employés** (identifiant, nom affiché, rôle,
  magasin) : mots de passe hachés (PBKDF2-HMAC-SHA256, sel aléatoire, 200 000 itérations), jamais affichés.
  Un administrateur peut désactiver ou supprimer un compte.
- Streamlit n'envoie aucune statistique d'usage (`gatherUsageStats = false`).
- La base et les CSV sont exclus du dépôt git (`.gitignore`).

## Limites connues

- Le compteur anti-force brute vit dans la session Streamlit : recharger la page le remet à zéro.
- Les comptes de démo sont créés automatiquement si la table `utilisateurs` est vide : changer leurs mots de passe.
- Par défaut, Streamlit écoute sur toutes les interfaces réseau ; pour un usage sur un seul poste :
  `python -m streamlit run app.py --server.address 127.0.0.1`.
- Les données affichées sont mises en cache une heure (ou jusqu'au bouton « Recharger les données »).
- Le lecteur CSV traite une ligne de fichier à la fois : un champ entre guillemets contenant un
  retour à la ligne n'est pas pris en charge.
- Les onglets « paresseux » (seul l'onglet ouvert est calculé) demandent Streamlit 1.57 ou plus ;
  le CSS du thème s'appuie sur des attributs internes de Streamlit (`data-testid`) qui peuvent changer.

---

## Adaptation au sujet Market+ (Groupe 3)

| Exigence du sujet | Réponse dans l'application |
|---|---|
| Un tableau de bord par magasin + accès siège | rôle `responsable` (son magasin, tous les onglets) ; `dirigeant` = siège (tous les magasins) |
| Un magasin ne voit que ses données | filtre imposé côté serveur (`backend/permissions.py`, `ROLES_MONO_MAGASIN`) |
| CSV exportés chaque nuit, import automatique ou manuel | `ingestion/import_csv.php` (planifiable) + page d'upload `ingestion/public/` |
| Comparaisons inter-sites | onglet Synthèse : rentabilité par magasin, CA par jour et par magasin, CA vs énergie |
| Rentabilité énergétique | indicateurs CA/kWh, marge après énergie, corrélation CA/énergie |
| Prototype limité à 2–3 magasins | 3 magasins : Pau, Bayonne, Tarbes |
| Anonymisation | liste blanche de colonnes, `carte_fidelite` supprimée, ventes agrégées par heure |

Comptes supplémentaires (un par magasin) : `magasin.pau`, `magasin.bayonne`, `magasin.tarbes` — mot de passe `Magasin2026!`.

### Données fictives en SQL (sans passer par les CSV)

```powershell
C:\xampp\php\php.exe ingestion/charger_sql.php
```
Charge `database/donnees_fictives.sql` : 30 jours de données jusqu'à hier, générées en SQL pur
(CTE récursives, valeurs pseudo-aléatoires déterministes). Le script est rejouable.
