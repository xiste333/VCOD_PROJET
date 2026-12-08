import matplotlib

matplotlib.use("Agg")

import seaborn as sns

PALETTE_MAGASINS = ["#257de0", "#f47230", "#00b894"]


def appliquer_theme_graphique():
    """Style commun à tous les graphiques.

    TODO (Mickael) : couleurs de fond, grille discrète, police, une couleur fixe par magasin.
    """
    sns.set_theme(style="whitegrid")


def format_euros(x):
    """12345.6 → « 12 346 € » (format français)."""
    return f"{x:,.0f} €".replace(",", " ")
