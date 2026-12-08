import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns

from frontend.theme import PALETTE_MAGASINS


def figure_vide(titre):
    """Figure affichée quand il n'y a aucune donnée."""
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.set_title(titre, loc="left")
    ax.text(0.5, 0.5, "Aucune donnée pour cette sélection", ha="center", va="center", transform=ax.transAxes)
    ax.axis("off")
    return fig


def fig_ca_par_jour(ca_jour):
    """Chiffre d'affaires par jour, une courbe par magasin.

    TODO (Mickael) : axe en euros, tendance en pointillés, légende plus lisible.
    """
    if ca_jour.empty:
        return figure_vide("Chiffre d'affaires par jour")
    fig, ax = plt.subplots(figsize=(10, 4))
    sns.lineplot(data=ca_jour, x="date", y="ca", hue="magasin", palette=PALETTE_MAGASINS[: ca_jour["magasin"].nunique()], ax=ax)
    ax.set_title("Chiffre d'affaires par jour", loc="left")
    ax.set_xlabel("")
    ax.set_ylabel("€")
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig


def fig_top_produits(top):
    """TODO (Mickael) : barres horizontales des meilleurs produits (CA, avec la marge en foncé)."""
    return figure_vide("Meilleurs produits")


def fig_rentabilite_magasins(rentabilite):
    """TODO (Mickael) : comparaison des magasins (CA, marge, marge après énergie)."""
    return figure_vide("Rentabilité par magasin")
