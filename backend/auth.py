import hashlib
import hmac
import os
from datetime import datetime

from backend.db import connexion, lire
from backend.permissions import DOMAINES, ROLES, ROLES_MONO_MAGASIN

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
    ("vendeur.pau", "Vendeur2026!", "Vendeur Pau", "employe", 1, "ventes"),
    ("logistique.bayonne", "Logistique2026!", "Logistique Bayonne", "employe", 2, "stocks"),
    ("technique.tarbes", "Technique2026!", "Technique Tarbes", "employe", 3, "energie"),
    ("magasin.pau", "Magasin2026!", "Responsable Pau", "responsable", 1, None),
    ("magasin.bayonne", "Magasin2026!", "Responsable Bayonne", "responsable", 2, None),
    ("magasin.tarbes", "Magasin2026!", "Responsable Tarbes", "responsable", 3, None),
]

COLONNES_PUBLIQUES = "id, identifiant, nom_affiche, role, magasin_id, domaine, actif"


def hacher_mot_de_passe(mdp, sel=None):
    """Hache un mot de passe avec PBKDF2-SHA256 et un sel aléatoire ; renvoie (hash, sel) en hexadécimal."""
    sel = os.urandom(16) if sel is None else bytes.fromhex(sel) if isinstance(sel, str) else sel
    empreinte = hashlib.pbkdf2_hmac("sha256", mdp.encode("utf-8"), sel, ITERATIONS)
    return empreinte.hex(), sel.hex()


def verifier_mot_de_passe(mdp, hash_hex, sel_hex):
    """Vrai si le mot de passe correspond au hash (comparaison en temps constant)."""
    calcule, _ = hacher_mot_de_passe(mdp, sel_hex)
    return hmac.compare_digest(calcule, hash_hex)


def initialiser_utilisateurs(db_path=None):
    """Crée la table des utilisateurs et, si elle est vide, les comptes de démonstration."""
    with connexion(db_path) as conn:
        conn.execute(SCHEMA_UTILISATEURS)
        if conn.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0] == 0:
            for identifiant, mdp, nom, role, magasin, domaine in COMPTES_DEMO:
                inserer(conn, identifiant, nom, mdp, role, magasin, domaine)


def inserer(conn, identifiant, nom_affiche, mdp, role, magasin_id, domaine):
    """Insère un compte dont les valeurs ont déjà été vérifiées ; renvoie son id."""
    hash_hex, sel_hex = hacher_mot_de_passe(mdp)
    curseur = conn.execute(
        "INSERT INTO utilisateurs (identifiant, nom_affiche, mot_de_passe_hash, sel, role, magasin_id, domaine, cree_le)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (identifiant, nom_affiche, hash_hex, sel_hex, role, magasin_id, domaine, datetime.now().isoformat(timespec="seconds")),
    )
    return curseur.lastrowid


def verifier_droits(role, magasin_id, domaine):
    """Contrôle la cohérence rôle / magasin / domaine et renvoie les valeurs à enregistrer.

    Un responsable a un magasin, un employé a un magasin et un domaine, le siège n'a ni l'un ni l'autre.
    """
    if role not in ROLES:
        raise ValueError(f"Rôle invalide : {role}.")
    if role not in ROLES_MONO_MAGASIN:
        return None, None
    if magasin_id is None:
        raise ValueError("Un responsable ou un employé doit être rattaché à un magasin.")
    if role == "responsable":
        return int(magasin_id), None
    if domaine not in DOMAINES:
        raise ValueError("Un employé doit avoir un domaine : ventes, stocks ou energie.")
    return int(magasin_id), domaine


def verifier_mdp(mdp):
    """Refuse les mots de passe de moins de 8 caractères."""
    if not mdp or len(mdp) < 8:
        raise ValueError("Le mot de passe doit faire au moins 8 caractères.")


def authentifier(identifiant, mdp, db_path=None):
    """Renvoie l'utilisateur (dict) si l'identifiant et le mot de passe sont bons et le compte actif, sinon None."""
    with connexion(db_path) as conn:
        ligne = conn.execute(
            f"SELECT {COLONNES_PUBLIQUES}, mot_de_passe_hash, sel FROM utilisateurs WHERE identifiant = ?",
            ((identifiant or "").strip(),),
        ).fetchone()
    if ligne is None:
        return None
    utilisateur = dict(zip(COLONNES_PUBLIQUES.split(", "), ligne[:7]))
    if not utilisateur["actif"] or not verifier_mot_de_passe(mdp or "", ligne[7], ligne[8]):
        return None
    return utilisateur


def lister_utilisateurs(db_path=None):
    """Tous les comptes, sans le hash ni le sel."""
    return lire(f"SELECT {COLONNES_PUBLIQUES} FROM utilisateurs ORDER BY id", db_path=db_path)


def creer_utilisateur(identifiant, nom_affiche, mdp, role, magasin_id=None, domaine=None, db_path=None):
    """Crée un compte après vérification ; renvoie son id. Lève ValueError en cas de problème."""
    identifiant = (identifiant or "").strip()
    nom_affiche = (nom_affiche or "").strip()
    if len(identifiant) < 3 or not nom_affiche:
        raise ValueError("L'identifiant (3 caractères minimum) et le nom affiché sont obligatoires.")
    verifier_mdp(mdp)
    magasin_id, domaine = verifier_droits(role, magasin_id, domaine)
    with connexion(db_path) as conn:
        if conn.execute("SELECT 1 FROM utilisateurs WHERE identifiant = ?", (identifiant,)).fetchone():
            raise ValueError(f"L'identifiant « {identifiant} » est déjà pris.")
        return inserer(conn, identifiant, nom_affiche, mdp, role, magasin_id, domaine)


def compter_autres_admins(conn, id_utilisateur):
    """Nombre d'administrateurs actifs autres que id_utilisateur."""
    return conn.execute(
        "SELECT COUNT(*) FROM utilisateurs WHERE role = 'admin' AND actif = 1 AND id <> ?", (int(id_utilisateur),)
    ).fetchone()[0]


def modifier_utilisateur(id_utilisateur, nom_affiche=None, role=None, magasin_id=None, domaine=None, actif=None, db_path=None):
    """Modifie le nom, les droits ou l'état d'un compte. Le dernier admin actif ne peut pas perdre ses droits."""
    with connexion(db_path) as conn:
        actuel = conn.execute("SELECT nom_affiche, role, actif FROM utilisateurs WHERE id = ?", (int(id_utilisateur),)).fetchone()
        if actuel is None:
            raise ValueError("Compte introuvable.")
        nom_affiche = (nom_affiche or actuel[0]).strip()
        role = role or actuel[1]
        actif = actuel[2] if actif is None else int(bool(actif))
        magasin_id, domaine = verifier_droits(role, magasin_id, domaine)
        if actuel[1] == "admin" and (role != "admin" or not actif) and compter_autres_admins(conn, id_utilisateur) == 0:
            raise ValueError("Opération impossible : c'est le dernier administrateur actif.")
        conn.execute(
            "UPDATE utilisateurs SET nom_affiche = ?, role = ?, magasin_id = ?, domaine = ?, actif = ? WHERE id = ?",
            (nom_affiche, role, magasin_id, domaine, actif, int(id_utilisateur)),
        )


def definir_actif(id_utilisateur, actif, db_path=None):
    """Active ou désactive un compte (en gardant ses droits)."""
    compte = lire("SELECT role, magasin_id, domaine FROM utilisateurs WHERE id = ?", [int(id_utilisateur)], db_path)
    if compte.empty:
        raise ValueError("Compte introuvable.")
    magasin = None if compte["magasin_id"].isna()[0] else int(compte["magasin_id"][0])
    modifier_utilisateur(id_utilisateur, role=compte["role"][0], magasin_id=magasin,
                         domaine=compte["domaine"][0], actif=actif, db_path=db_path)


def changer_mot_de_passe(id_utilisateur, nouveau, db_path=None):
    """Remplace le mot de passe d'un compte (nouveau sel, nouveau hash)."""
    verifier_mdp(nouveau)
    hash_hex, sel_hex = hacher_mot_de_passe(nouveau)
    with connexion(db_path) as conn:
        conn.execute("UPDATE utilisateurs SET mot_de_passe_hash = ?, sel = ? WHERE id = ?", (hash_hex, sel_hex, int(id_utilisateur)))


def supprimer_utilisateur(id_utilisateur, demandeur_id, db_path=None):
    """Supprime un compte. Interdit de se supprimer soi-même ou de supprimer le dernier admin actif."""
    if int(id_utilisateur) == int(demandeur_id):
        raise ValueError("Vous ne pouvez pas supprimer votre propre compte.")
    with connexion(db_path) as conn:
        role = conn.execute("SELECT role FROM utilisateurs WHERE id = ?", (int(id_utilisateur),)).fetchone()
        if role is None:
            raise ValueError("Compte introuvable.")
        if role[0] == "admin" and compter_autres_admins(conn, id_utilisateur) == 0:
            raise ValueError("Opération impossible : c'est le dernier administrateur actif.")
        conn.execute("DELETE FROM utilisateurs WHERE id = ?", (int(id_utilisateur),))
