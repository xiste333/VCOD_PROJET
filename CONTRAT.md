# Contrat d'interface — Tableau de bord multi-magasins

Ce fichier est **la source de vérité** entre les 3 parties du projet. Chaque partie
peut évoluer librement à l'intérieur de son dossier tant qu'elle respecte ce contrat.

| Partie | Responsable (GitHub) | Techno | Dossiers / fichiers |
|---|---|---|---|
| Ingestion CSV → Base de données | **NikolasWoloszyn** | PHP 8.2 (PDO SQLite) | `ingestion/` |
| Fonctionnalités / Backend | **xiste333** | Python : streamlit, pandas, numpy | `backend/`, `app.py`, `requirements.txt` |
| Interface / Frontend | **mikael** | Python : matplotlib, seaborn (rendu dans Streamlit) | `frontend/`, `.streamlit/config.toml` |

Flux : `CSV quotidiens` → **PHP** (validation, anonymisation RGPD, agrégation) → `data/magasins.db` (SQLite)
→ **backend** (auth, droits, requêtes, KPI pandas/numpy) → **frontend** (graphiques matplotlib/seaborn) → Streamlit.

Règles transverses :
- Le frontend **ne lit jamais la base** : il reçoit des `DataFrame`/`dict` déjà filtrés par le backend.
- Le backend **n'écrit jamais** dans les tables de données (seulement dans `utilisateurs`).
- Le PHP **ne touche jamais** à la table `utilisateurs`.
- Aucune donnée client (RGPD) : pas de suivi par client, les colonnes personnelles des CSV sont supprimées à l'import.
- Chemin de la base : variable d'environnement `DASHBOARD_DB`, sinon `<racine>/data/magasins.db`.
  Un chemin relatif dans `DASHBOARD_DB` part de la **racine du projet** (pas du dossier courant), en PHP comme en Python.
- PHP : `C:\xampp\php\php.exe` (pas dans le PATH sur la machine de dev).

---

## 1. Fichiers CSV sources (`data/csv/`)

Type détecté par le **préfixe du nom de fichier**. Séparateur `,` ou `;` détecté automatiquement.
BOM UTF-8 toléré. En-têtes normalisés (minuscules, sans accents, espaces → `_`) puis passés par la table d'alias.

| Fichier | Colonnes attendues (après alias) | Remarques |
|---|---|---|
| `magasins.csv` | `id, nom, ville, surface_m2` | référentiel |
| `produits.csv` | `id, nom, categorie, prix_achat, prix_vente` | référentiel |
| `ventes_YYYY-MM-DD.csv` | `ticket_id, date, heure, magasin_id, produit_id, quantite, prix_unitaire` (+ `carte_fidelite` = donnée personnelle **supprimée**) | lignes de tickets, **agrégées** à l'import par (date, heure, magasin, produit) |
| `stocks_YYYY-MM-DD.csv` | `date, magasin_id, produit_id, quantite, seuil_alerte` | photo du stock en fin de journée |
| `energie_YYYY-MM-DD.csv` | `date, heure, magasin_id, kwh, cout_eur` | fichier généré en `;` avec en-têtes alias `id_magasin, conso_kwh, cout` |

Alias minimum : `id_magasin|store_id|magasin → magasin_id`, `id_produit|product_id|produit → produit_id`,
`qte|qty|quantity → quantite`, `prix|price → prix_unitaire`, `conso_kwh|consommation_kwh|consommation → kwh`,
`cout|cout_euros|cost → cout_eur`, `seuil|seuil_min → seuil_alerte`.

Politique RGPD : **liste blanche** de colonnes par type. Toute autre colonne est ignorée et
listée dans `imports.colonnes_supprimees`.

Validation ligne par ligne (ligne rejetée + comptée, le fichier continue) : date `YYYY-MM-DD` valide,
`heure` entier 0–23, quantités entières ≥ 0 (> 0 pour les ventes), prix/kwh numériques ≥ 0,
`magasin_id`/`produit_id` existants. Colonne obligatoire manquante → fichier entier rejeté (`statut = 'rejete'`).

Import **idempotent** : réimporter le même fichier donne exactement le même état (UPSERT, pas de doublons).

## 2. Schéma SQLite (`ingestion/schema.sql`, créé par le PHP)

```sql
CREATE TABLE IF NOT EXISTS magasins (
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, ville TEXT NOT NULL, surface_m2 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS produits (
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, categorie TEXT NOT NULL,
  prix_achat REAL NOT NULL, prix_vente REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS ventes (            -- agrégé par heure, aucune donnée client
  date TEXT NOT NULL, heure INTEGER NOT NULL,
  magasin_id INTEGER NOT NULL REFERENCES magasins(id),
  produit_id INTEGER NOT NULL REFERENCES produits(id),
  quantite INTEGER NOT NULL, prix_unitaire REAL NOT NULL,   -- prix moyen pondéré
  PRIMARY KEY (date, heure, magasin_id, produit_id)
);
CREATE TABLE IF NOT EXISTS frequentation (     -- nb de tickets distincts par heure
  date TEXT NOT NULL, heure INTEGER NOT NULL,
  magasin_id INTEGER NOT NULL REFERENCES magasins(id),
  nb_tickets INTEGER NOT NULL,
  PRIMARY KEY (date, heure, magasin_id)
);
CREATE TABLE IF NOT EXISTS stocks (
  date TEXT NOT NULL, magasin_id INTEGER NOT NULL REFERENCES magasins(id),
  produit_id INTEGER NOT NULL REFERENCES produits(id),
  quantite INTEGER NOT NULL, seuil_alerte INTEGER NOT NULL,
  PRIMARY KEY (date, magasin_id, produit_id)
);
CREATE TABLE IF NOT EXISTS energie (
  date TEXT NOT NULL, heure INTEGER NOT NULL,
  magasin_id INTEGER NOT NULL REFERENCES magasins(id),
  kwh REAL NOT NULL, cout_eur REAL NOT NULL,
  PRIMARY KEY (date, heure, magasin_id)
);
CREATE TABLE IF NOT EXISTS imports (
  id INTEGER PRIMARY KEY AUTOINCREMENT, fichier TEXT NOT NULL, type TEXT NOT NULL,
  lignes_ok INTEGER NOT NULL, lignes_rejetees INTEGER NOT NULL,
  colonnes_supprimees TEXT NOT NULL DEFAULT '', statut TEXT NOT NULL,   -- 'ok' | 'partiel' | 'rejete'
  message TEXT NOT NULL DEFAULT '', date_import TEXT NOT NULL            -- ISO 8601
);
```
Dates stockées en TEXT `YYYY-MM-DD`. La base est ouverte en `PRAGMA journal_mode=WAL` (lecture Streamlit pendant l'import).

Table gérée **uniquement par le backend** (`CREATE TABLE IF NOT EXISTS` dans `backend/auth.py`) :
```sql
CREATE TABLE IF NOT EXISTS utilisateurs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, identifiant TEXT NOT NULL UNIQUE,
  nom_affiche TEXT NOT NULL, mot_de_passe_hash TEXT NOT NULL, sel TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin','dirigeant','responsable','employe')),
  magasin_id INTEGER REFERENCES magasins(id), domaine TEXT CHECK (domaine IN ('ventes','stocks','energie')),
  actif INTEGER NOT NULL DEFAULT 1, cree_le TEXT NOT NULL
);
```

## 3. Rôles et droits (analyse des besoins)

| Rôle | Magasins visibles | Onglets |
|---|---|---|
| `employe` | **son** magasin uniquement | **son** domaine uniquement (`ventes` \| `stocks` \| `energie`) |
| `dirigeant` (siège) | tous | `synthese, ventes, stocks, energie` |
| `responsable` (Market+) | **son** magasin uniquement | `synthese, ventes, stocks, energie` |
| `admin` | tous | `synthese, ventes, stocks, energie, administration` |

Identifiants d'onglets → libellés : `synthese` "📊 Synthèse", `ventes` "🛒 Ventes", `stocks` "📦 Stocks",
`energie` "⚡ Énergie", `administration` "🔐 Administration".

Objet `utilisateur` (dict) : `{"id", "identifiant", "nom_affiche", "role", "magasin_id", "domaine", "actif"}`.

## 4. API backend (Python, `backend/`) — sans import de streamlit sauf `administration.py`

`backend/config.py` : `RACINE: Path`, `DB_PATH: Path` (env `DASHBOARD_DB`), `TTL_CACHE = 3600`.

`backend/db.py` — tous les paramètres `magasins` sont `tuple[int, ...] | None` (None = tous) ; `db_path` optionnel partout.
| Fonction | Retour (colonnes exactes) |
|---|---|
| `base_prete(db_path=None) -> bool` | tables présentes et `ventes` non vide |
| `periode_disponible() -> tuple[date, date] \| None` | min/max de `ventes.date` |
| `charger_magasins() -> DataFrame` | `id, nom, ville, surface_m2` |
| `charger_ventes(magasins, debut, fin)` | `date`(datetime64), `heure`, `magasin_id`, `magasin`, `produit_id`, `produit`, `categorie`, `quantite`, `prix_unitaire`, `prix_achat`, `ca`, `marge` |
| `charger_frequentation(magasins, debut, fin)` | `date, heure, magasin_id, magasin, nb_tickets` |
| `charger_energie(magasins, debut, fin)` | `date, heure, magasin_id, magasin, kwh, cout_eur` |
| `charger_stocks(magasins, jour=None)` | dernière photo ≤ `jour` : `date, magasin_id, magasin, produit_id, produit, categorie, quantite, seuil_alerte` |
| `charger_imports(limite=50)` | `id, fichier, type, lignes_ok, lignes_rejetees, colonnes_supprimees, statut, message, date_import` |

`ca = quantite * prix_unitaire`, `marge = quantite * (prix_unitaire - prix_achat)`.

`backend/kpis.py` (pandas/numpy, **toutes** les fonctions acceptent un DataFrame vide et renvoient un résultat vide aux bonnes colonnes) :
| Fonction | Retour |
|---|---|
| `periode_precedente(debut, fin) -> (date, date)` | période de même durée juste avant |
| `kpis_synthese(ventes, energie, frequentation, ventes_prec=None, energie_prec=None, frequentation_prec=None) -> dict` | clés `ca, marge, taux_marge (0-1), articles, tickets, panier_moyen, kwh, cout_energie, ca_par_kwh, marge_apres_energie` + `delta: dict` mêmes clés → variation relative (0.05 = +5 %) ou `None` |
| `ca_par_jour(ventes)` | `date, magasin, ca, marge` |
| `tendance_ca(ventes, horizon=7) -> dict` | `{"pente": float (€/jour), "historique": DF[date, ca], "projection": DF[date, ca_prevu]}` (régression `numpy.polyfit`) |
| `ca_par_heure(ventes)` | `heure, magasin, ca_moyen` (CA moyen par jour pour cette heure) |
| `matrice_jour_heure(ventes)` | pivot : index = jours FR ordonnés (`Lundi`…`Dimanche`, seulement ceux présents), colonnes = heures (int), valeurs = CA moyen, `NaN` si fermé |
| `top_produits(ventes, n=10)` | `produit, categorie, quantite, ca, marge` (tri CA décroissant) |
| `ca_par_categorie(ventes)` | `categorie, ca, marge, taux_marge` |
| `alertes_stock(stocks, ventes=None)` | `magasin, produit, categorie, quantite, seuil_alerte, ventes_jour, couverture_jours, niveau` (`niveau` ∈ `rupture` (=0), `critique` (≤ seuil), `faible` (couverture < 3 j)) tri par gravité |
| `stock_par_categorie(stocks)` | `magasin, categorie, quantite, sous_seuil` |
| `energie_par_heure(energie)` | `heure, magasin, kwh_moyen` |
| `energie_par_jour(energie)` | `date, magasin, kwh, cout_eur` |
| `ca_vs_energie(ventes, energie)` | `date, magasin, ca, kwh, ca_par_kwh` (une ligne par jour et magasin) |
| `correlation_ca_energie(df) -> float \| None` | `numpy.corrcoef(ca, kwh)` ; `None` si < 3 lignes ou variance nulle |
| `rentabilite_par_magasin(ventes, energie, magasins)` | `magasin, ca, marge, cout_energie, marge_apres_energie, ca_par_kwh, ca_par_m2` (tri marge_apres_energie décroissant) |

`backend/permissions.py` : constantes `ROLES`, `DOMAINES`, `ONGLETS` (dict id → libellé) ;
`onglets_autorises(u) -> list[str]`, `magasins_autorises(u) -> list[int] | None`,
`filtrer_magasins(u, selection) -> tuple[int, ...] | None` (intersection ; un employé est toujours forcé sur son magasin),
`peut_administrer(u) -> bool`.

`backend/auth.py` (PBKDF2-HMAC-SHA256 stdlib, sel aléatoire, `hmac.compare_digest`) :
`initialiser_utilisateurs(db_path=None)` (crée la table + comptes de démo si vide), `hacher_mot_de_passe(mdp, sel=None) -> (hash_hex, sel_hex)`,
`verifier_mot_de_passe(mdp, hash_hex, sel_hex) -> bool`, `authentifier(identifiant, mdp) -> dict | None` (None si inactif),
`lister_utilisateurs() -> DataFrame` (sans hash ni sel), `creer_utilisateur(identifiant, nom_affiche, mdp, role, magasin_id=None, domaine=None) -> int`,
`modifier_utilisateur(id, **champs)`, `changer_mot_de_passe(id, nouveau)`, `definir_actif(id, actif)`, `supprimer_utilisateur(id, demandeur_id)`.
Erreurs métier → `ValueError` avec message en français (mdp < 8 caractères, employé sans magasin/domaine, identifiant déjà pris,
suppression de soi-même ou du dernier admin actif, rôle/domaine invalide).

Comptes de démo (à changer en production) :
| Identifiant | Mot de passe | Rôle | Magasin | Domaine |
|---|---|---|---|---|
| `admin` | `Admin2026!` | admin | — | — |
| `direction` | `Direction2026!` | dirigeant | — | — |
| `vendeur.pau` | `Vendeur2026!` | employe | 1 | ventes |
| `logistique.bayonne` | `Logistique2026!` | employe | 2 | stocks |
| `technique.tarbes` | `Technique2026!` | employe | 3 | energie |

`backend/administration.py` : `page_administration(utilisateur_courant: dict) -> None` (Streamlit : liste, création,
modification des droits, activation, réinitialisation mdp, suppression, historique des imports).

`app.py` (racine, propriété backend) : `st.set_page_config(layout="wide")`, appelle `frontend.views.appliquer_style()`,
message clair si `base_prete()` est faux (« lancez l'import PHP »), formulaire de connexion
(clés de widgets : `login_identifiant`, `login_mdp`, bouton de soumission libellé `Se connecter`),
barre latérale (utilisateur, filtre magasins limité aux droits, période bornée par `periode_disponible`, défaut = 30 derniers jours,
bouton `Se déconnecter`), puis un `st.tabs` par onglet autorisé. Les chargeurs `db.*` sont enveloppés
dans `st.cache_data(ttl=TTL_CACHE)` dans `app.py` (renouvellement horaire de la donnée).

## 5. API frontend (Python, `frontend/`)

`frontend/charts.py` — chaque fonction reçoit **exactement** la sortie du KPI homonyme et renvoie une
`matplotlib.figure.Figure` (jamais `plt.show()`). Entrée vide → figure avec « Aucune donnée pour cette sélection ».
| Fonction | Entrée |
|---|---|
| `fig_ca_par_jour(ca_jour, tendance=None)` | `ca_par_jour`, `tendance_ca` |
| `fig_ca_par_heure(ca_heure)` | `ca_par_heure` |
| `fig_heatmap_jour_heure(matrice)` | `matrice_jour_heure` |
| `fig_top_produits(top)` | `top_produits` |
| `fig_ca_par_categorie(categories)` | `ca_par_categorie` |
| `fig_stock_par_categorie(stock_cat)` | `stock_par_categorie` |
| `fig_energie_par_heure(energie_heure)` | `energie_par_heure` |
| `fig_energie_par_jour(energie_jour)` | `energie_par_jour` |
| `fig_ca_vs_energie(ca_energie)` | `ca_vs_energie` |
| `fig_rentabilite_magasins(rentabilite)` | `rentabilite_par_magasin` |

`frontend/theme.py` : palette (une couleur stable par nom de magasin), thème seaborn, CSS,
`format_euros(x) -> "12 345 €"`, `format_pct(x) -> "+5,2 %"`, `format_nombre(x) -> "12 345"` (format français).

`frontend/views.py` (rendu Streamlit, ferme chaque figure après `st.pyplot`) :
`appliquer_style()`, `afficher_entete(utilisateur, debut, fin)`, `afficher_kpis(kpis)`,
`vue_synthese(kpis, ca_jour, tendance, rentabilite)`, `vue_ventes(ca_jour, ca_heure, matrice, top, categories)`,
`vue_stocks(alertes, stock_categories)`, `vue_energie(energie_heure, energie_jour, ca_energie, correlation)`,
`afficher_message_vide(message)`.
