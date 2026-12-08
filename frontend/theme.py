import matplotlib

matplotlib.use("Agg")

import seaborn as sns

COULEURS = {
    "fond": "#ffffff",
    "texte": "#191919",
    "texte_secondaire": "#666666",
    "grille": "#e7e7e7",
    "neutre": "#4d4d4d",
    "accent": "#1b64be",
    "ca": "#9dc8f7",
    "marge": "#1757ac",
}

PALETTE_MAGASINS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2"]

NIVEAUX_STOCK = {"rupture": "🔴 Rupture", "critique": "🟠 Critique", "faible": "🟡 Faible"}

ordre_magasins = []

CSS = """
<style>
div[data-testid="stMetric"] {
    background: #ffffff; border: 1px solid #e3e7ee; border-radius: 12px;
    padding: 0.9rem 1rem; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}
div[data-testid="stMetricLabel"] p { color: #666666; font-weight: 600; }
.entete-titre { font-size: 1.6rem; font-weight: 700; margin: 0; }
.entete-sous-titre { color: #666666; margin: 0 0 0.6rem 0; }
.badge { display: inline-block; padding: 0.15rem 0.6rem; border-radius: 999px;
         background: #e6f0fc; color: #1b64be; font-weight: 600; margin-right: 0.4rem; }
.point-cle { background: #eef5fe; border-left: 4px solid #1b64be; padding: 0.6rem 0.9rem;
             border-radius: 6px; margin: 0.3rem 0; }
</style>
"""


def enregistrer_magasins(noms):
    """Mémorise l'ordre des magasins pour que chacun garde toujours la même couleur."""
    for nom in noms:
        if nom not in ordre_magasins:
            ordre_magasins.append(nom)


def couleur_magasin(nom):
    """Couleur fixe d'un magasin, la même dans tous les graphiques."""
    enregistrer_magasins([nom])
    return PALETTE_MAGASINS[ordre_magasins.index(nom) % len(PALETTE_MAGASINS)]


def couleurs_magasins(noms):
    """Dictionnaire nom du magasin → couleur, utilisable comme palette seaborn."""
    return {nom: couleur_magasin(nom) for nom in noms}


def appliquer_theme_graphique():
    """Style commun à tous les graphiques matplotlib / seaborn."""
    sns.set_theme(style="whitegrid", rc={
        "figure.facecolor": COULEURS["fond"],
        "axes.facecolor": COULEURS["fond"],
        "axes.edgecolor": COULEURS["grille"],
        "grid.color": COULEURS["grille"],
        "axes.labelcolor": COULEURS["texte_secondaire"],
        "xtick.color": COULEURS["texte_secondaire"],
        "ytick.color": COULEURS["texte_secondaire"],
        "text.color": COULEURS["texte"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "axes.titlesize": 12,
        "font.size": 10,
    })


def format_nombre(x, decimales=0):
    """12345.6 → « 12 346 » (format français : espace pour les milliers, virgule décimale)."""
    if x is None or x != x:
        return "—"
    texte = f"{x:,.{decimales}f}"
    return texte.replace(",", " ").replace(".", ",")


def format_euros(x, decimales=0):
    """12345.6 → « 12 346 € »."""
    return "—" if x is None or x != x else f"{format_nombre(x, decimales)} €"


def format_pct(x, decimales=1):
    """0.052 → « +5,2 % »."""
    if x is None or x != x:
        return "—"
    signe = "+" if x > 0 else ""
    return f"{signe}{format_nombre(x * 100, decimales)} %"


def format_euros_axe(x, _position=None):
    """Format des graduations en euros sur les axes (k€ au-delà de 10 000)."""
    if abs(x) >= 10_000:
        return f"{format_nombre(x / 1000)} k€"
    return f"{format_nombre(x)} €"
