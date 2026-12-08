ROLES = ("admin", "dirigeant", "responsable", "employe")
DOMAINES = ("ventes", "stocks", "energie")

ONGLETS = {
    "synthese": "📊 Synthèse",
    "ventes": "🛒 Ventes",
    "stocks": "📦 Stocks",
    "energie": "⚡ Énergie",
    "administration": "🔐 Administration",
}

LIBELLES_ROLES = {
    "admin": "Administrateur",
    "dirigeant": "Dirigeant (siège)",
    "responsable": "Responsable de magasin",
    "employe": "Employé",
}
LIBELLES_DOMAINES = {"ventes": "Ventes", "stocks": "Stocks", "energie": "Énergie"}

ROLES_MONO_MAGASIN = ("responsable", "employe")


def est_valide(utilisateur):
    """Vrai si l'utilisateur existe, est actif, a un rôle connu et un magasin s'il en faut un."""
    if not utilisateur or not utilisateur.get("actif", 1) or utilisateur.get("role") not in ROLES:
        return False
    if utilisateur["role"] in ROLES_MONO_MAGASIN and utilisateur.get("magasin_id") is None:
        return False
    if utilisateur["role"] == "employe" and utilisateur.get("domaine") not in DOMAINES:
        return False
    return True


def onglets_autorises(utilisateur):
    """Onglets visibles : son domaine pour un employé, tout le tableau de bord sinon, + administration pour l'admin."""
    if not est_valide(utilisateur):
        return []
    if utilisateur["role"] == "employe":
        return [utilisateur["domaine"]]
    if utilisateur["role"] == "admin":
        return ["synthese", "ventes", "stocks", "energie", "administration"]
    return ["synthese", "ventes", "stocks", "energie"]


def magasins_autorises(utilisateur):
    """Magasins visibles : None = tous (siège), sinon la liste avec son seul magasin."""
    if not est_valide(utilisateur):
        return []
    if utilisateur["role"] in ROLES_MONO_MAGASIN:
        return [int(utilisateur["magasin_id"])]
    return None


def filtrer_magasins(utilisateur, selection):
    """Croise la sélection faite dans l'interface avec les droits (contrôle côté serveur).

    Un responsable ou un employé est toujours ramené à son magasin, quoi que l'interface envoie.
    """
    autorises = magasins_autorises(utilisateur)
    choix = sorted({int(m) for m in (selection or [])})
    if autorises is None:
        return tuple(choix) if choix else None
    return tuple(autorises)


def peut_administrer(utilisateur):
    """Vrai seulement pour un administrateur actif."""
    return est_valide(utilisateur) and utilisateur["role"] == "admin"
