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
    """Construit la clause WHERE (période + magasins) et ses paramètres (toujours avec des « ? »)."""
    sql = f" WHERE {table}.date BETWEEN ? AND ?"
    params = [str(debut), str(fin)]
    if magasins is not None:
        sql += f" AND {table}.magasin_id IN ({','.join('?' * len(magasins)) or 'NULL'})"
        params += list(magasins)
    return sql, params


def base_prete(db_path=None):
    """Vrai si la base existe et contient au moins une vente."""
    try:
        return lire("SELECT COUNT(*) AS n FROM ventes", db_path=db_path)["n"][0] > 0
    except (sqlite3.Error, pd.errors.DatabaseError):
        return False


def periode_disponible(db_path=None):
    """Première et dernière date de vente."""
    df = lire("SELECT MIN(date) AS debut, MAX(date) AS fin FROM ventes", db_path=db_path)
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
    """TODO (Mathis) : nombre de tickets par heure — colonnes date, heure, magasin_id, magasin, nb_tickets."""
    return pd.DataFrame(columns=["date", "heure", "magasin_id", "magasin", "nb_tickets"])


def charger_energie(magasins, debut, fin, db_path=None):
    """TODO (Mathis) : consommation horaire — colonnes date, heure, magasin_id, magasin, kwh, cout_eur."""
    return pd.DataFrame(columns=["date", "heure", "magasin_id", "magasin", "kwh", "cout_eur"])


def charger_stocks(magasins, jour=None, db_path=None):
    """TODO (Mathis) : dernière photo des stocks — voir CONTRAT.md §4."""
    return pd.DataFrame(columns=["date", "magasin_id", "magasin", "produit_id", "produit", "categorie", "quantite", "seuil_alerte"])
