from datetime import timedelta

import numpy as np
import pandas as pd

JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


def diviser(a, b):
    """Division qui renvoie 0 au lieu de planter quand le diviseur vaut 0."""
    return float(a) / float(b) if b else 0.0


def periode_precedente(debut, fin):
    """Période de même durée juste avant [debut, fin] (pour calculer les évolutions)."""
    duree = fin - debut
    return debut - duree - timedelta(days=1), debut - timedelta(days=1)


def totaux(ventes, energie, frequentation):
    """Indicateurs clés d'une période : CA, marge, tickets, énergie et rentabilité énergétique."""
    ca = ventes["ca"].sum()
    marge = ventes["marge"].sum()
    tickets = int(frequentation["nb_tickets"].sum())
    kwh = energie["kwh"].sum()
    cout = energie["cout_eur"].sum()
    return {
        "ca": float(ca),
        "marge": float(marge),
        "taux_marge": diviser(marge, ca),
        "articles": int(ventes["quantite"].sum()),
        "tickets": tickets,
        "panier_moyen": diviser(ca, tickets),
        "kwh": float(kwh),
        "cout_energie": float(cout),
        "ca_par_kwh": diviser(ca, kwh),
        "marge_apres_energie": float(marge - cout),
    }


def kpis_synthese(ventes, energie, frequentation, ventes_prec=None, energie_prec=None, frequentation_prec=None):
    """Indicateurs de la période + leur évolution (0.05 = +5 %) par rapport à la période précédente."""
    kpis = totaux(ventes, energie, frequentation)
    kpis["delta"] = {cle: None for cle in list(kpis)}
    if ventes_prec is None or energie_prec is None or frequentation_prec is None:
        return kpis
    precedent = totaux(ventes_prec, energie_prec, frequentation_prec)
    for cle, valeur in precedent.items():
        if valeur:
            kpis["delta"][cle] = (kpis[cle] - valeur) / abs(valeur)
    return kpis


def ca_par_jour(ventes):
    """CA et marge par jour et par magasin."""
    if ventes.empty:
        return pd.DataFrame(columns=["date", "magasin", "ca", "marge"])
    return ventes.groupby(["date", "magasin"], as_index=False)[["ca", "marge"]].sum()


def tendance_ca(ventes, horizon=7):
    """Tendance du CA total par une régression linéaire (numpy.polyfit) et projection sur `horizon` jours."""
    historique = ventes.groupby("date", as_index=False)["ca"].sum() if not ventes.empty else pd.DataFrame(columns=["date", "ca"])
    if len(historique) < 2:
        return {"pente": 0.0, "historique": historique, "projection": pd.DataFrame(columns=["date", "ca_prevu"])}
    x = (historique["date"] - historique["date"].min()).dt.days.to_numpy()
    pente, origine = np.polyfit(x, historique["ca"].to_numpy(), 1)
    jours_futurs = np.arange(x.max() + 1, x.max() + 1 + horizon)
    projection = pd.DataFrame({
        "date": [historique["date"].min() + timedelta(days=int(j)) for j in jours_futurs],
        "ca_prevu": pente * jours_futurs + origine,
    })
    return {"pente": float(pente), "historique": historique, "projection": projection}


def ca_par_heure(ventes):
    """CA moyen par heure de la journée et par magasin."""
    if ventes.empty:
        return pd.DataFrame(columns=["heure", "magasin", "ca_moyen"])
    par_jour = ventes.groupby(["date", "heure", "magasin"], as_index=False)["ca"].sum()
    resultat = par_jour.groupby(["heure", "magasin"], as_index=False)["ca"].mean()
    return resultat.rename(columns={"ca": "ca_moyen"})


def matrice_jour_heure(ventes):
    """Tableau jour de la semaine × heure du CA moyen (NaN quand le magasin est fermé)."""
    if ventes.empty:
        return pd.DataFrame()
    par_heure = ventes.groupby(["date", "heure"], as_index=False)["ca"].sum()
    par_heure["jour"] = par_heure["date"].dt.dayofweek.map(lambda i: JOURS[i])
    matrice = par_heure.pivot_table(index="jour", columns="heure", values="ca", aggfunc="mean")
    return matrice.reindex([jour for jour in JOURS if jour in matrice.index])


def top_produits(ventes, n=10):
    """Les n produits qui rapportent le plus de CA."""
    if ventes.empty:
        return pd.DataFrame(columns=["produit", "categorie", "quantite", "ca", "marge"])
    resultat = ventes.groupby(["produit", "categorie"], as_index=False)[["quantite", "ca", "marge"]].sum()
    return resultat.sort_values("ca", ascending=False).head(n).reset_index(drop=True)


def ca_par_categorie(ventes):
    """CA, marge et taux de marge par catégorie de produits."""
    if ventes.empty:
        return pd.DataFrame(columns=["categorie", "ca", "marge", "taux_marge"])
    resultat = ventes.groupby("categorie", as_index=False)[["ca", "marge"]].sum()
    resultat["taux_marge"] = resultat["marge"] / resultat["ca"].replace(0, np.nan)
    return resultat.sort_values("ca", ascending=False).reset_index(drop=True)


def alertes_stock(stocks, ventes=None):
    """Produits à surveiller : rupture (0), critique (≤ seuil) ou faible (moins de 3 jours de ventes en stock)."""
    colonnes = ["magasin", "produit", "categorie", "quantite", "seuil_alerte", "ventes_jour", "couverture_jours", "niveau"]
    if stocks.empty:
        return pd.DataFrame(columns=colonnes)
    df = stocks.copy()
    df["ventes_jour"] = np.nan
    if ventes is not None and not ventes.empty:
        moyenne = ventes.groupby(["magasin_id", "produit_id"])["quantite"].sum() / ventes["date"].nunique()
        df["ventes_jour"] = df.set_index(["magasin_id", "produit_id"]).index.map(moyenne)
    df["couverture_jours"] = df["quantite"] / df["ventes_jour"].replace(0, np.nan)
    df["niveau"] = np.select(
        [df["quantite"] == 0, df["quantite"] <= df["seuil_alerte"], df["couverture_jours"] < 3],
        ["rupture", "critique", "faible"],
        default="",
    )
    df = df[df["niveau"] != ""].copy()
    df["gravite"] = df["niveau"].map({"rupture": 0, "critique": 1, "faible": 2})
    df = df.sort_values(["gravite", "quantite"])
    return df[colonnes].reset_index(drop=True)


def stock_par_categorie(stocks):
    """Quantité en stock et nombre de produits sous le seuil, par magasin et par catégorie."""
    if stocks.empty:
        return pd.DataFrame(columns=["magasin", "categorie", "quantite", "sous_seuil"])
    df = stocks.assign(sous_seuil=(stocks["quantite"] <= stocks["seuil_alerte"]).astype(int))
    return df.groupby(["magasin", "categorie"], as_index=False)[["quantite", "sous_seuil"]].sum()


def energie_par_heure(energie):
    """Consommation moyenne (kWh) pour chaque heure de la journée, par magasin."""
    if energie.empty:
        return pd.DataFrame(columns=["heure", "magasin", "kwh_moyen"])
    resultat = energie.groupby(["heure", "magasin"], as_index=False)["kwh"].mean()
    return resultat.rename(columns={"kwh": "kwh_moyen"})


def energie_par_jour(energie):
    """Consommation (kWh) et coût par jour et par magasin."""
    if energie.empty:
        return pd.DataFrame(columns=["date", "magasin", "kwh", "cout_eur"])
    return energie.groupby(["date", "magasin"], as_index=False)[["kwh", "cout_eur"]].sum()


def ca_vs_energie(ventes, energie):
    """CA et kWh du même jour pour chaque magasin, et le CA généré par kWh consommé."""
    if ventes.empty or energie.empty:
        return pd.DataFrame(columns=["date", "magasin", "ca", "kwh", "ca_par_kwh"])
    ca = ventes.groupby(["date", "magasin"], as_index=False)["ca"].sum()
    kwh = energie.groupby(["date", "magasin"], as_index=False)["kwh"].sum()
    df = ca.merge(kwh, on=["date", "magasin"])
    df["ca_par_kwh"] = df["ca"] / df["kwh"].replace(0, np.nan)
    return df


def correlation_ca_energie(df):
    """Coefficient de corrélation entre CA et kWh (entre -1 et 1), None s'il n'est pas calculable."""
    if len(df) < 3 or df["ca"].std() == 0 or df["kwh"].std() == 0:
        return None
    return float(np.corrcoef(df["ca"], df["kwh"])[0, 1])


def rentabilite_par_magasin(ventes, energie, magasins):
    """Comparaison des magasins : CA, marge, coût de l'énergie, CA par kWh et par m²."""
    colonnes = ["magasin", "ca", "marge", "cout_energie", "marge_apres_energie", "ca_par_kwh", "ca_par_m2"]
    if ventes.empty and energie.empty:
        return pd.DataFrame(columns=colonnes)
    ca = ventes.groupby("magasin")[["ca", "marge"]].sum()
    conso = energie.groupby("magasin").agg(cout_energie=("cout_eur", "sum"), kwh=("kwh", "sum"))
    df = ca.join(conso, how="outer").fillna(0).reset_index()
    surfaces = magasins.set_index("nom")["surface_m2"]
    df["marge_apres_energie"] = df["marge"] - df["cout_energie"]
    df["ca_par_kwh"] = df["ca"] / df["kwh"].replace(0, np.nan)
    df["ca_par_m2"] = df["ca"] / df["magasin"].map(surfaces)
    return df.sort_values("marge_apres_energie", ascending=False)[colonnes].reset_index(drop=True)
