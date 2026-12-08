import matplotlib.pyplot as plt
import streamlit as st

from frontend import charts
from frontend.theme import CSS, NIVEAUX_STOCK, appliquer_theme_graphique, format_euros, format_nombre, format_pct

ROLES = {
    "admin": "Administrateur",
    "dirigeant": "Dirigeant (siège)",
    "responsable": "Responsable de magasin",
    "employe": "Employé",
}
DOMAINES = {"ventes": "Ventes", "stocks": "Stocks", "energie": "Énergie"}


def appliquer_style():
    """Applique le thème des graphiques et le CSS de la page (une fois au démarrage)."""
    appliquer_theme_graphique()
    st.markdown(CSS, unsafe_allow_html=True)


def afficher_message_vide(message):
    """Message affiché à la place d'un graphique ou d'un onglet sans données."""
    st.info(message, icon="ℹ️")


def afficher_figure(fig):
    """Affiche une figure matplotlib en pleine largeur puis la ferme pour libérer la mémoire."""
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def afficher_points_cles(phrases):
    """Encadré « points clés » : quelques phrases pour aider à la décision."""
    for phrase in phrases:
        st.markdown(f'<div class="point-cle">{phrase}</div>', unsafe_allow_html=True)


def afficher_entete(utilisateur, debut, fin):
    """En-tête de page : titre, nom de l'utilisateur, rôle et période affichée."""
    role = ROLES.get(utilisateur.get("role"), "")
    if utilisateur.get("role") == "employe":
        role += " · " + DOMAINES.get(utilisateur.get("domaine"), "")
    st.markdown(
        '<p class="entete-titre">Market+ · Pilotage multi-sites</p>'
        f'<p class="entete-sous-titre">Bonjour {utilisateur.get("nom_affiche", "")} '
        f'<span class="badge">{role}</span> du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}</p>',
        unsafe_allow_html=True,
    )


def afficher_kpis(kpis):
    """Cartes des indicateurs clés avec leur évolution par rapport à la période précédente."""
    delta = kpis.get("delta", {})
    cartes = [
        ("Chiffre d'affaires", format_euros(kpis["ca"]), delta.get("ca"), "normal"),
        ("Marge brute", format_euros(kpis["marge"]), delta.get("marge"), "normal"),
        ("Panier moyen", format_euros(kpis["panier_moyen"], 2), delta.get("panier_moyen"), "normal"),
        ("Électricité (kWh)", format_nombre(kpis["kwh"]), delta.get("kwh"), "inverse"),
        ("CA par kWh", format_euros(kpis["ca_par_kwh"], 2), delta.get("ca_par_kwh"), "normal"),
        ("Marge après énergie", format_euros(kpis["marge_apres_energie"]), delta.get("marge_apres_energie"), "normal"),
    ]
    for colonne, (titre, valeur, evolution, sens) in zip(st.columns(len(cartes)), cartes):
        colonne.metric(titre, valeur, None if evolution is None else format_pct(evolution), delta_color=sens)


def vue_synthese(kpis, ca_jour, tendance, rentabilite):
    """Onglet Synthèse : indicateurs, points clés, évolution du CA et comparaison des magasins."""
    if ca_jour.empty and rentabilite.empty:
        afficher_message_vide("Aucune donnée sur la période et les magasins sélectionnés.")
        return
    afficher_kpis(kpis)
    phrases = []
    if tendance["pente"]:
        sens = "progresse" if tendance["pente"] > 0 else "recule"
        phrases.append(f"Le CA quotidien {sens} d'environ <b>{format_euros(abs(tendance['pente']))} par jour</b>.")
    if len(rentabilite) > 1:
        meilleur = rentabilite.iloc[0]
        moins_bon = rentabilite.iloc[-1]
        phrases.append(f"<b>{meilleur['magasin']}</b> est le plus rentable après énergie "
                       f"({format_euros(meilleur['marge_apres_energie'])}), "
                       f"<b>{moins_bon['magasin']}</b> est à analyser en priorité.")
    if kpis["marge"]:
        phrases.append(f"L'électricité absorbe <b>{format_nombre(100 * kpis['cout_energie'] / kpis['marge'], 1)} %</b> "
                       "de la marge brute.")
    afficher_points_cles(phrases)
    afficher_figure(charts.fig_ca_par_jour(ca_jour, tendance))
    afficher_figure(charts.fig_rentabilite_magasins(rentabilite))
    if not rentabilite.empty:
        st.dataframe(
            rentabilite, hide_index=True, width="stretch",
            column_config={
                "magasin": "Magasin",
                "ca": st.column_config.NumberColumn("CA", format="%.0f €"),
                "marge": st.column_config.NumberColumn("Marge", format="%.0f €"),
                "cout_energie": st.column_config.NumberColumn("Coût énergie", format="%.0f €"),
                "marge_apres_energie": st.column_config.NumberColumn("Marge après énergie", format="%.0f €"),
                "ca_par_kwh": st.column_config.NumberColumn("CA / kWh", format="%.2f €"),
                "ca_par_m2": st.column_config.NumberColumn("CA / m²", format="%.0f €"),
            },
        )


def vue_ventes(ca_jour, ca_heure, matrice, top, categories):
    """Onglet Ventes : évolution, heures d'affluence, meilleurs produits et catégories."""
    if ca_jour.empty:
        afficher_message_vide("Aucune vente sur la période et les magasins sélectionnés.")
        return
    phrases = []
    if not ca_heure.empty:
        meilleure_heure = ca_heure.groupby("heure")["ca_moyen"].sum().idxmax()
        phrases.append(f"Heure la plus rentable : <b>{meilleure_heure}h</b>.")
    if not top.empty:
        phrases.append(f"Produit n°1 : <b>{top.iloc[0]['produit']}</b> ({format_euros(top.iloc[0]['ca'])}).")
    afficher_points_cles(phrases)
    afficher_figure(charts.fig_ca_par_jour(ca_jour))
    gauche, droite = st.columns(2)
    with gauche:
        afficher_figure(charts.fig_ca_par_heure(ca_heure))
    with droite:
        afficher_figure(charts.fig_heatmap_jour_heure(matrice))
    gauche, droite = st.columns(2)
    with gauche:
        afficher_figure(charts.fig_top_produits(top))
    with droite:
        afficher_figure(charts.fig_ca_par_categorie(categories))


def vue_stocks(alertes, stock_categories):
    """Onglet Stocks : alertes (ruptures, niveaux critiques) et stock par catégorie."""
    if stock_categories.empty:
        afficher_message_vide("Aucun inventaire disponible à cette date pour les magasins sélectionnés.")
        return
    ruptures = int((alertes["niveau"] == "rupture").sum())
    critiques = int((alertes["niveau"] == "critique").sum())
    colonnes = st.columns(3)
    colonnes[0].metric("Ruptures", ruptures)
    colonnes[1].metric("Niveau critique", critiques)
    colonnes[2].metric("Couverture faible", int((alertes["niveau"] == "faible").sum()))
    if ruptures:
        afficher_points_cles([f"⚠️ <b>{ruptures} produit(s) en rupture</b> : à réapprovisionner en priorité."])
    if alertes.empty:
        st.success("Aucun produit en alerte.")
    else:
        st.dataframe(
            alertes.assign(niveau=alertes["niveau"].map(NIVEAUX_STOCK)), hide_index=True, width="stretch",
            column_config={
                "magasin": "Magasin", "produit": "Produit", "categorie": "Catégorie", "quantite": "Stock",
                "seuil_alerte": "Seuil",
                "ventes_jour": st.column_config.NumberColumn("Ventes / jour", format="%.1f"),
                "couverture_jours": st.column_config.NumberColumn("Couverture (jours)", format="%.1f"),
                "niveau": "Niveau",
            },
        )
    afficher_figure(charts.fig_stock_par_categorie(stock_categories))


def vue_energie(energie_heure, energie_jour, ca_energie, correlation):
    """Onglet Énergie : profil sur 24 h, consommation par jour et lien avec le chiffre d'affaires."""
    if energie_jour.empty:
        afficher_message_vide("Aucune mesure de consommation sur la période sélectionnée.")
        return
    phrases = []
    if not ca_energie.empty:
        efficacite = ca_energie.groupby("magasin")["ca_par_kwh"].mean().sort_values()
        phrases.append(f"Magasin le plus efficace : <b>{efficacite.index[-1]}</b> "
                       f"({format_euros(efficacite.iloc[-1], 2)} de CA par kWh).")
    if correlation is not None:
        force = "forte" if abs(correlation) >= 0.7 else "moyenne" if abs(correlation) >= 0.4 else "faible"
        phrases.append(f"Corrélation CA / consommation : <b>{format_nombre(correlation, 2)}</b> ({force}).")
    afficher_points_cles(phrases)
    gauche, droite = st.columns(2)
    with gauche:
        afficher_figure(charts.fig_energie_par_heure(energie_heure))
    with droite:
        afficher_figure(charts.fig_energie_par_jour(energie_jour))
    if not ca_energie.empty:
        afficher_figure(charts.fig_ca_vs_energie(ca_energie))
