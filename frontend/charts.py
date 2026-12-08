import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.ticker import FuncFormatter

from frontend.theme import COULEURS, couleur_magasin, couleurs_magasins, format_euros, format_euros_axe, format_nombre

TAILLE = (10, 4)


def figure_vide(titre):
    """Figure affichée quand il n'y a aucune donnée à dessiner."""
    fig, ax = plt.subplots(figsize=TAILLE)
    ax.set_title(titre, loc="left")
    ax.text(0.5, 0.5, "Aucune donnée pour cette sélection", ha="center", va="center",
            color=COULEURS["texte_secondaire"], transform=ax.transAxes)
    ax.axis("off")
    return fig


def axe_euros(ax, axe="y"):
    """Affiche les graduations d'un axe en euros."""
    formateur = FuncFormatter(format_euros_axe)
    if axe == "y":
        ax.yaxis.set_major_formatter(formateur)
    else:
        ax.xaxis.set_major_formatter(formateur)


def axe_heures(ax):
    """Affiche les heures sous la forme « 8h »."""
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x)}h"))


def fig_ca_par_jour(ca_jour, tendance=None):
    """CA par jour : une courbe par magasin, plus le total et sa projection en pointillés."""
    if ca_jour.empty:
        return figure_vide("Chiffre d'affaires par jour")
    fig, ax = plt.subplots(figsize=TAILLE)
    magasins = list(ca_jour["magasin"].unique())
    sns.lineplot(data=ca_jour, x="date", y="ca", hue="magasin", palette=couleurs_magasins(magasins), ax=ax, linewidth=1.8)
    if tendance is not None and len(magasins) > 1:
        total = tendance["historique"]
        ax.plot(total["date"], total["ca"], color=COULEURS["neutre"], linewidth=2.2, label="Total")
    if tendance is not None and not tendance["projection"].empty:
        projection = tendance["projection"]
        if len(magasins) == 1:
            ax.plot(projection["date"], projection["ca_prevu"], linestyle="--", color=couleur_magasin(magasins[0]),
                    label="Projection 7 j")
        else:
            ax.plot(projection["date"], projection["ca_prevu"], linestyle="--", color=COULEURS["neutre"],
                    label="Projection 7 j")
        ax.set_title(f"Chiffre d'affaires par jour (tendance : {format_euros(tendance['pente'])} / jour)", loc="left")
    else:
        ax.set_title("Chiffre d'affaires par jour", loc="left")
    axe_euros(ax)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.legend(frameon=False, ncol=5, loc="upper left", fontsize=9)
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig


def fig_ca_par_heure(ca_heure):
    """CA moyen à chaque heure d'ouverture, une courbe par magasin."""
    if ca_heure.empty:
        return figure_vide("CA moyen par heure")
    fig, ax = plt.subplots(figsize=TAILLE)
    sns.lineplot(data=ca_heure, x="heure", y="ca_moyen", hue="magasin", marker="o",
                 palette=couleurs_magasins(ca_heure["magasin"].unique()), ax=ax)
    ax.set_title("CA moyen par heure", loc="left")
    axe_euros(ax)
    axe_heures(ax)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.legend(frameon=False, title="")
    fig.tight_layout()
    return fig


def fig_heatmap_jour_heure(matrice):
    """Carte de chaleur jour × heure du CA moyen (case vide = magasin fermé)."""
    if matrice.empty or matrice.isna().all().all():
        return figure_vide("CA moyen par jour et par heure")
    fig, ax = plt.subplots(figsize=TAILLE)
    sns.heatmap(matrice, cmap="Blues", linewidths=0.5, linecolor="white", ax=ax,
                cbar_kws={"format": FuncFormatter(format_euros_axe)})
    ax.set_title("CA moyen par jour et par heure", loc="left")
    ax.set_xticklabels([f"{int(float(t.get_text()))}h" for t in ax.get_xticklabels()])
    ax.set_xlabel("")
    ax.set_ylabel("")
    fig.tight_layout()
    return fig


def fig_top_produits(top):
    """Meilleurs produits par CA, en barres horizontales (la marge en foncé)."""
    if top.empty:
        return figure_vide("Meilleurs produits")
    fig, ax = plt.subplots(figsize=(10, 0.4 * len(top) + 1.2))
    ax.barh(top["produit"], top["ca"], color=COULEURS["ca"], label="Chiffre d'affaires")
    ax.barh(top["produit"], top["marge"], color=COULEURS["marge"], label="dont marge")
    ax.invert_yaxis()
    ax.set_title("Meilleurs produits", loc="left")
    axe_euros(ax, "x")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    return fig


def fig_ca_par_categorie(categories):
    """CA et marge par catégorie de produits."""
    if categories.empty:
        return figure_vide("Chiffre d'affaires par catégorie")
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.barh(categories["categorie"], categories["ca"], color=COULEURS["ca"], label="Chiffre d'affaires")
    ax.barh(categories["categorie"], categories["marge"], color=COULEURS["marge"], label="dont marge")
    for position, ligne in enumerate(categories.itertuples()):
        ax.text(ligne.ca, position, f"  {format_euros(ligne.ca)} · marge {ligne.taux_marge:.0%}", va="center", fontsize=9)
    ax.invert_yaxis()
    ax.set_title("Chiffre d'affaires par catégorie", loc="left")
    axe_euros(ax, "x")
    ax.set_xlim(0, categories["ca"].max() * 1.35)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    return fig


def fig_stock_par_categorie(stock_cat):
    """Quantité en stock par catégorie, une barre par magasin."""
    if stock_cat.empty:
        return figure_vide("Stock par catégorie")
    fig, ax = plt.subplots(figsize=TAILLE)
    sns.barplot(data=stock_cat, x="categorie", y="quantite", hue="magasin",
                palette=couleurs_magasins(stock_cat["magasin"].unique()), ax=ax)
    ax.set_title(f"Stock par catégorie ({int(stock_cat['sous_seuil'].sum())} produit(s) sous le seuil d'alerte)", loc="left")
    ax.set_xlabel("")
    ax.set_ylabel("Unités en stock")
    ax.legend(frameon=False, title="")
    fig.tight_layout()
    return fig


def fig_energie_par_heure(energie_heure):
    """Profil de consommation sur 24 h (kWh moyen par heure), une courbe par magasin."""
    if energie_heure.empty:
        return figure_vide("Profil de consommation sur 24 h")
    fig, ax = plt.subplots(figsize=TAILLE)
    for magasin, groupe in energie_heure.groupby("magasin"):
        ax.plot(groupe["heure"], groupe["kwh_moyen"], color=couleur_magasin(magasin), label=magasin, linewidth=2)
        ax.fill_between(groupe["heure"], groupe["kwh_moyen"], color=couleur_magasin(magasin), alpha=0.08)
    ax.set_title("Profil de consommation sur 24 h", loc="left")
    axe_heures(ax)
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylabel("kWh moyen")
    ax.legend(frameon=False)
    fig.tight_layout()
    return fig


def fig_energie_par_jour(energie_jour):
    """Consommation (kWh) par jour et par magasin ; le coût total en titre."""
    if energie_jour.empty:
        return figure_vide("Consommation par jour")
    fig, ax = plt.subplots(figsize=TAILLE)
    sns.lineplot(data=energie_jour, x="date", y="kwh", hue="magasin",
                 palette=couleurs_magasins(energie_jour["magasin"].unique()), ax=ax)
    total_kwh = format_nombre(energie_jour["kwh"].sum())
    ax.set_title(f"Consommation par jour (total : {total_kwh} kWh, {format_euros(energie_jour['cout_eur'].sum())})", loc="left")
    ax.set_xlabel("")
    ax.set_ylabel("kWh")
    ax.legend(frameon=False, title="")
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig


def fig_ca_vs_energie(ca_energie):
    """Nuage de points CA vs kWh (un point = un jour d'un magasin) avec la droite de régression."""
    if ca_energie.empty:
        return figure_vide("Chiffre d'affaires et consommation")
    fig, ax = plt.subplots(figsize=TAILLE)
    sns.regplot(data=ca_energie, x="kwh", y="ca", scatter=False, color=COULEURS["neutre"], ax=ax,
                line_kws={"linestyle": "--", "linewidth": 1.2})
    sns.scatterplot(data=ca_energie, x="kwh", y="ca", hue="magasin",
                    palette=couleurs_magasins(ca_energie["magasin"].unique()), ax=ax, s=40)
    ax.set_title("Chiffre d'affaires et consommation (un point = un jour)", loc="left")
    axe_euros(ax)
    ax.set_xlabel("kWh consommés")
    ax.set_ylabel("")
    ax.legend(frameon=False, title="")
    fig.tight_layout()
    return fig


def fig_rentabilite_magasins(rentabilite):
    """Comparaison des magasins : CA, marge et marge après coût de l'énergie."""
    if rentabilite.empty:
        return figure_vide("Rentabilité par magasin")
    donnees = rentabilite.melt(id_vars="magasin", value_vars=["ca", "marge", "marge_apres_energie"])
    donnees["variable"] = donnees["variable"].map(
        {"ca": "Chiffre d'affaires", "marge": "Marge", "marge_apres_energie": "Marge après énergie"})
    fig, ax = plt.subplots(figsize=TAILLE)
    sns.barplot(data=donnees, x="magasin", y="value", hue="variable",
                palette=[COULEURS["ca"], COULEURS["marge"], "#00b894"], ax=ax)
    ax.set_title("Rentabilité par magasin", loc="left")
    axe_euros(ax)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.legend(frameon=False, title="")
    fig.tight_layout()
    return fig
