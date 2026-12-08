import hashlib
import hmac
import os
from datetime import datetime

from backend.db import connexion

ITERATIONS = 200_000

SCHEMA_UTILISATEURS = """
CREATE TABLE IF NOT EXISTS utilisateurs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, identifiant TEXT NOT NULL UNIQUE,
  nom_affiche TEXT NOT NULL, mot_de_passe_hash TEXT NOT NULL, sel TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin','dirigeant','responsable','employe')),
  magasin_id INTEGER REFERENCES magasins(id), domaine TEXT CHECK (domaine IN ('ventes','stocks','energie')),
  actif INTEGER NOT NULL DEFAULT 1, cree_le TEXT NOT NULL
)
"""

COMPTES_DEMO = [
    ("admin", "Admin2026!", "Administrateur", "admin", None, None),
    ("direction", "Direction2026!", "Direction", "dirigeant", None, None),
    ("magasin.pau", "Magasin2026!", "Responsable Pau", "responsable", 1, None),
]


def hacher_mot_de_passe(mdp, sel=None):
    """Hache un mot de passe avec PBKDF2-SHA256 et un sel aléatoire ; renvoie (hash, sel) en hexadécimal."""
    sel = os.urandom(16) if sel is None else bytes.fromhex(sel)
    return hashlib.pbkdf2_hmac("sha256", mdp.encode("utf-8"), sel, ITERATIONS).hex(), sel.hex()


def initialiser_utilisateurs(db_path=None):
    """Crée la table des utilisateurs et, si elle est vide, quelques comptes de démonstration."""
    with connexion(db_path) as conn:
        conn.execute(SCHEMA_UTILISATEURS)
        if conn.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0] == 0:
            for identifiant, mdp, nom, role, magasin, domaine in COMPTES_DEMO:
                hash_hex, sel_hex = hacher_mot_de_passe(mdp)
                conn.execute(
                    "INSERT INTO utilisateurs (identifiant, nom_affiche, mot_de_passe_hash, sel, role, magasin_id, domaine, cree_le)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (identifiant, nom, hash_hex, sel_hex, role, magasin, domaine, datetime.now().isoformat(timespec="seconds")),
                )


def authentifier(identifiant, mdp, db_path=None):
    """Renvoie l'utilisateur (dict) si l'identifiant et le mot de passe sont bons, sinon None."""
    with connexion(db_path) as conn:
        ligne = conn.execute(
            "SELECT id, identifiant, nom_affiche, role, magasin_id, domaine, actif, mot_de_passe_hash, sel"
            " FROM utilisateurs WHERE identifiant = ?",
            ((identifiant or "").strip(),),
        ).fetchone()
    if ligne is None or not ligne[6]:
        return None
    calcule, _ = hacher_mot_de_passe(mdp or "", ligne[8])
    if not hmac.compare_digest(calcule, ligne[7]):
        return None
    return dict(zip(["id", "identifiant", "nom_affiche", "role", "magasin_id", "domaine", "actif"], ligne[:7]))


def creer_utilisateur(identifiant, nom_affiche, mdp, role, magasin_id=None, domaine=None, db_path=None):
    """TODO (Mathis) : créer un compte après vérification (mdp ≥ 8 caractères, magasin/domaine selon le rôle)."""
    raise NotImplementedError("Création de compte pas encore faite.")
