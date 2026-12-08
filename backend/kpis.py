import pandas as pd


def kpis_synthese(ventes):
    """Premiers indicateurs : chiffre d'affaires, marge et nombre d'articles vendus.

    TODO (Mathis) : panier moyen (table frequentation), kWh, coût de l'énergie, CA par kWh,
    marge après énergie et évolution par rapport à la période précédente (voir CONTRAT.md §4).
    """
    return {
        "ca": float(ventes["ca"].sum()),
        "marge": float(ventes["marge"].sum()),
        "articles": int(ventes["quantite"].sum()),
    }


def ca_par_jour(ventes):
    """CA et marge par jour et par magasin."""
    if ventes.empty:
        return pd.DataFrame(columns=["date", "magasin", "ca", "marge"])
    return ventes.groupby(["date", "magasin"], as_index=False)[["ca", "marge"]].sum()


def top_produits(ventes, n=10):
    """TODO (Mathis) : les n produits qui rapportent le plus de CA (produit, categorie, quantite, ca, marge)."""
    return pd.DataFrame(columns=["produit", "categorie", "quantite", "ca", "marge"])


def rentabilite_par_magasin(ventes, energie, magasins):
    """TODO (Mathis) : comparaison des magasins (CA, marge, coût énergie, CA/kWh, CA/m²)."""
    return pd.DataFrame(columns=["magasin", "ca", "marge", "cout_energie", "marge_apres_energie", "ca_par_kwh", "ca_par_m2"])
