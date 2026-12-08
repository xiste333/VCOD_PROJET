import sqlite3
from contextlib import contextmanager

import pandas as pd

from backend import config


@contextmanager
def connexion(db_path=None):
    """Ouvre une connexion SQLite, valide les modifications à la fin puis la ferme."""
    conn = sqlite3.connect(str(db_path or config.DB_PATH))
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def lire(sql, params=(), db_path=None):
    """Exécute une requête SELECT et renvoie le résultat sous forme de DataFrame."""
    with connexion(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=list(params))


def filtre(magasins, debut, fin, table):
    """Construit la clause WHERE (période + magasins) et ses paramètres.

    magasins vaut None pour « tous les magasins ». Les valeurs passent toujours
    par des « ? » : jamais de valeur collée dans le texte SQL (injection SQL).
    """
    sql = f" WHERE {table}.date BETWEEN ? AND ?"
    params = [str(debut), str(fin)]
    if magasins is not None:
        sql += f" AND {table}.magasin_id IN ({','.join('?' * len(magasins)) or 'NULL'})"
        params += list(magasins)
    return sql, params


def base_prete(db_path=None):
    """Vrai si la base existe, contient les tables et au moins une vente."""
    try:
        return lire("SELECT COUNT(*) AS n FROM ventes", db_path=db_path)["n"][0] > 0
    except (sqlite3.Error, pd.errors.DatabaseError):
        return False


def periode_disponible(db_path=None):
    """Première et dernière date de vente, ou None si la base est vide."""
    df = lire("SELECT MIN(date) AS debut, MAX(date) AS fin FROM ventes", db_path=db_path)
    if df["debut"][0] is None:
        return None
    return pd.to_datetime(df["debut"][0]).date(), pd.to_datetime(df["fin"][0]).date()


def charger_magasins(db_path=None):
    """Liste des magasins : id, nom, ville, surface_m2."""
    return lire("SELECT id, nom, ville, surface_m2 FROM magasins ORDER BY id", db_path=db_path)


def charger_ventes(magasins, debut, fin, db_path=None):
    """Ventes agrégées par heure, avec le nom du magasin et du produit, le CA et la marge."""
    where, params = filtre(magasins, debut, fin, "v")
    df = lire(
        "SELECT v.date, v.heure, v.magasin_id, m.nom AS magasin, v.produit_id, p.nom AS produit,"
        " p.categorie, v.quantite, v.prix_unitaire, p.prix_achat,"
        " v.quantite * v.prix_unitaire AS ca, v.quantite * (v.prix_unitaire - p.prix_achat) AS marge"
        " FROM ventes v JOIN magasins m ON m.id = v.magasin_id JOIN produits p ON p.id = v.produit_id"
        + where + " ORDER BY v.date, v.heure",
        params, db_path,
    )
    df["date"] = pd.to_datetime(df["date"])
    return df


def charger_frequentation(magasins, debut, fin, db_path=None):
    """Nombre de tickets par heure et par magasin."""
    where, params = filtre(magasins, debut, fin, "f")
    df = lire(
        "SELECT f.date, f.heure, f.magasin_id, m.nom AS magasin, f.nb_tickets"
        " FROM frequentation f JOIN magasins m ON m.id = f.magasin_id" + where,
        params, db_path,
    )
    df["date"] = pd.to_datetime(df["date"])
    return df


def charger_energie(magasins, debut, fin, db_path=None):
    """Consommation électrique horaire (kWh et coût) par magasin."""
    where, params = filtre(magasins, debut, fin, "e")
    df = lire(
        "SELECT e.date, e.heure, e.magasin_id, m.nom AS magasin, e.kwh, e.cout_eur"
        " FROM energie e JOIN magasins m ON m.id = e.magasin_id" + where + " ORDER BY e.date, e.heure",
        params, db_path,
    )
    df["date"] = pd.to_datetime(df["date"])
    return df


def charger_stocks(magasins, jour=None, db_path=None):
    """Dernière photo des stocks disponible à la date `jour` (ou la plus récente)."""
    where, params = filtre(magasins, "0000-01-01", jour or "9999-12-31", "s")
    df = lire(
        "SELECT s.date, s.magasin_id, m.nom AS magasin, s.produit_id, p.nom AS produit, p.categorie,"
        " s.quantite, s.seuil_alerte"
        " FROM stocks s JOIN magasins m ON m.id = s.magasin_id JOIN produits p ON p.id = s.produit_id"
        + where + " AND s.date = (SELECT MAX(s.date) FROM stocks s" + where + ")",
        params + params, db_path,
    )
    df["date"] = pd.to_datetime(df["date"])
    return df


def charger_imports(limite=50, db_path=None):
    """Historique des derniers imports CSV (le plus récent en premier)."""
    return lire(
        "SELECT id, fichier, type, lignes_ok, lignes_rejetees, colonnes_supprimees, statut, message, date_import"
        " FROM imports ORDER BY id DESC LIMIT ?",
        [int(limite)], db_path,
    )
