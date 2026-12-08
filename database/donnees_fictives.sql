-- =====================================================================================
-- Market+ · Données fictives pour le prototype (SQLite)
-- -------------------------------------------------------------------------------------
-- Alternative aux CSV : remplit directement la base avec 30 jours de données fictives
-- (jusqu'à hier) pour 3 magasins et 20 produits. Aucune donnée client (RGPD) :
-- les ventes sont déjà agrégées par heure et par produit.
--
-- Chargement :   C:\xampp\php\php.exe ingestion/charger_sql.php
--   (ou n'importe quel client SQLite : sqlite3 data/magasins.db < database/donnees_fictives.sql)
--
-- Le script est rejouable : INSERT OR REPLACE sur les clés primaires.
-- Les nombres « aléatoires » viennent d'un hachage déterministe : mêmes données à chaque fois.
-- =====================================================================================

PRAGMA foreign_keys = ON;

-- ---------- Schéma (identique à ingestion/schema.sql) --------------------------------
CREATE TABLE IF NOT EXISTS magasins (
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, ville TEXT NOT NULL, surface_m2 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS produits (
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, categorie TEXT NOT NULL,
  prix_achat REAL NOT NULL, prix_vente REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS ventes (
  date TEXT NOT NULL, heure INTEGER NOT NULL,
  magasin_id INTEGER NOT NULL REFERENCES magasins(id),
  produit_id INTEGER NOT NULL REFERENCES produits(id),
  quantite INTEGER NOT NULL, prix_unitaire REAL NOT NULL,
  PRIMARY KEY (date, heure, magasin_id, produit_id)
);
CREATE TABLE IF NOT EXISTS frequentation (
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
  colonnes_supprimees TEXT NOT NULL DEFAULT '', statut TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT '', date_import TEXT NOT NULL
);

BEGIN TRANSACTION;

-- ---------- Référentiels ---------------------------------------------------------------
INSERT OR REPLACE INTO magasins (id, nom, ville, surface_m2) VALUES
  (1, 'Pau Centre',     'Pau',     850),
  (2, 'Bayonne Port',   'Bayonne', 1200),
  (3, 'Tarbes Arsenal', 'Tarbes',  650);

INSERT OR REPLACE INTO produits (id, nom, categorie, prix_achat, prix_vente) VALUES
  (1,  'Pâtes coquillettes 500 g',      'Épicerie', 0.89, 1.29),
  (2,  'Riz basmati 1 kg',              'Épicerie', 2.05, 2.95),
  (3,  'Café moulu 250 g',              'Épicerie', 2.39, 3.49),
  (4,  'Huile d''olive vierge 1 L',     'Épicerie', 6.80, 8.90),
  (5,  'Biscuits petit-beurre',         'Épicerie', 1.10, 1.85),
  (6,  'Eau minérale 6 x 1.5 L',        'Boissons', 2.30, 3.20),
  (7,  'Jus d''orange 1 L',             'Boissons', 1.55, 2.45),
  (8,  'Soda cola 1.5 L',               'Boissons', 1.30, 1.99),
  (9,  'Bière blonde 6 x 25 cl',        'Boissons', 3.95, 5.49),
  (10, 'Vin rouge Madiran 75 cl',       'Boissons', 5.40, 8.50),
  (11, 'Lait demi-écrémé 1 L',          'Frais',    0.89, 1.15),
  (12, 'Yaourts nature x8',             'Frais',    1.45, 2.10),
  (13, 'Beurre doux 250 g',             'Frais',    2.05, 2.79),
  (14, 'Jambon de Bayonne 4 tranches',  'Frais',    3.15, 4.90),
  (15, 'Fromage Ossau-Iraty 200 g',     'Frais',    3.80, 5.60),
  (16, 'Œufs plein air x12',            'Frais',    2.95, 3.85),
  (17, 'Gel douche 250 ml',             'Hygiène',  1.45, 2.60),
  (18, 'Dentifrice 75 ml',              'Hygiène',  1.30, 2.30),
  (19, 'Shampooing 250 ml',             'Hygiène',  1.95, 3.40),
  (20, 'Papier toilette x12',           'Hygiène',  4.20, 5.90);

-- ---------- Ventes agrégées par heure ---------------------------------------------------
-- Ouverture : lundi–samedi 8h–19h, dimanche 9h–11h. Pics à 12h et 17–18h, samedi +30 %.
-- Volume proportionnel à la surface du magasin, articles bon marché vendus plus souvent.
INSERT OR REPLACE INTO ventes (date, heure, magasin_id, produit_id, quantite, prix_unitaire)
WITH RECURSIVE
  jours(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM jours WHERE n < 30),
  heures(h) AS (SELECT 0 UNION ALL SELECT h + 1 FROM heures WHERE h < 23),
  base AS (
    SELECT date('now', '-' || j.n || ' day') AS d, j.n, h.h, m.id AS mid, m.surface_m2 AS surf,
           p.id AS pid, p.prix_vente AS pv
    FROM jours j, heures h, magasins m, produits p
  ),
  ouvert AS (
    SELECT * FROM base
    WHERE (strftime('%w', d) <> '0' AND h BETWEEN 8 AND 19)
       OR (strftime('%w', d) = '0' AND h BETWEEN 9 AND 11)
  ),
  calc AS (
    SELECT d, h, mid, pid, pv,
           (surf / 850.0) * (6.0 / pv)
           * CASE WHEN h = 12 THEN 1.8 WHEN h IN (17, 18) THEN 1.7 WHEN h IN (8, 19) THEN 0.6 ELSE 1.0 END
           * CASE WHEN strftime('%w', d) = '6' THEN 1.3 ELSE 1.0 END
           * (1.0 + (30 - n) * 0.004)                                           -- légère tendance haussière
           * (0.4 + abs((n * 7919 + h * 104729 + mid * 1299709 + pid * 15485863) % 1000) / 830.0) AS q
    FROM ouvert
  )
SELECT d, h, mid, pid, CAST(round(q) AS INTEGER), pv FROM calc WHERE round(q) >= 1;

-- ---------- Fréquentation (nombre de tickets ≈ articles / 2,6) --------------------------
INSERT OR REPLACE INTO frequentation (date, heure, magasin_id, nb_tickets)
SELECT date, heure, magasin_id, MAX(1, CAST(round(SUM(quantite) / 2.6) AS INTEGER))
FROM ventes
WHERE date >= date('now', '-30 day')
GROUP BY date, heure, magasin_id;

-- ---------- Énergie : 24 relevés par jour et par magasin --------------------------------
-- Talon (froid) proportionnel à la surface + surcharge aux heures d'ouverture.
-- Tarbes : équipement ancien, +35 % de kWh par m² (insight « rentabilité énergétique »).
-- Tarif : 0,2016 €/kWh en heures pleines (6h–22h), 0,1528 €/kWh en heures creuses.
INSERT OR REPLACE INTO energie (date, heure, magasin_id, kwh, cout_eur)
WITH RECURSIVE
  jours(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM jours WHERE n < 30),
  heures(h) AS (SELECT 0 UNION ALL SELECT h + 1 FROM heures WHERE h < 23),
  calc AS (
    SELECT date('now', '-' || j.n || ' day') AS d, h.h AS h, m.id AS mid,
           m.surface_m2
           * (0.035 + CASE WHEN h.h BETWEEN 7 AND 20 THEN 0.055 ELSE 0.0 END)
           * CASE WHEN m.id = 3 THEN 1.35 ELSE 1.0 END
           * (0.9 + abs((j.n * 31 + h.h * 17 + m.id * 101) % 200) / 1000.0) AS kwh
    FROM jours j, heures h, magasins m
  )
SELECT d, h, mid, round(kwh, 2),
       round(kwh * CASE WHEN h BETWEEN 6 AND 21 THEN 0.2016 ELSE 0.1528 END, 2)
FROM calc;

-- ---------- Stocks : photo de fin de journée ---------------------------------------------
-- Quelques produits passent sous le seuil d'alerte (15), certains tombent à 0.
INSERT OR REPLACE INTO stocks (date, magasin_id, produit_id, quantite, seuil_alerte)
WITH RECURSIVE jours(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM jours WHERE n < 30)
SELECT date('now', '-' || j.n || ' day'), m.id, p.id,
       CASE WHEN (j.n + m.id * 3 + p.id) % 23 = 0 THEN 0
            ELSE 5 + abs((j.n * 613 + m.id * 2741 + p.id * 9137) % 120) END,
       15
FROM jours j, magasins m, produits p;

-- ---------- Journal ------------------------------------------------------------------------
INSERT INTO imports (fichier, type, lignes_ok, lignes_rejetees, colonnes_supprimees, statut, message, date_import)
VALUES ('database/donnees_fictives.sql', 'sql', (SELECT COUNT(*) FROM ventes), 0, '', 'ok',
        'Jeu de données fictives chargé depuis le script SQL', strftime('%Y-%m-%dT%H:%M:%S', 'now'));

COMMIT;
