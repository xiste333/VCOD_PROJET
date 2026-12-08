from datetime import timedelta

import streamlit as st

from backend import auth, db, kpis, permissions
from backend.administration import page_administration
from backend.config import TTL_CACHE
from frontend import theme, views


@st.cache_data(ttl=TTL_CACHE)
def charger_magasins():
    """Référentiel des magasins (mis en cache une heure)."""
    return db.charger_magasins()


@st.cache_data(ttl=TTL_CACHE)
def charger_ventes(magasins, debut, fin):
    """Ventes de la période (mises en cache une heure : les données sont renouvelées chaque nuit)."""
    return db.charger_ventes(magasins, debut, fin)


@st.cache_data(ttl=TTL_CACHE)
def charger_frequentation(magasins, debut, fin):
    """Fréquentation de la période (en cache)."""
    return db.charger_frequentation(magasins, debut, fin)


@st.cache_data(ttl=TTL_CACHE)
def charger_energie(magasins, debut, fin):
    """Consommation électrique de la période (en cache)."""
    return db.charger_energie(magasins, debut, fin)


@st.cache_data(ttl=TTL_CACHE)
def charger_stocks(magasins, jour):
    """Dernière photo des stocks à la date donnée (en cache)."""
    return db.charger_stocks(magasins, jour)


def formulaire_connexion():
    """Affiche le formulaire de connexion ; renvoie l'utilisateur si les identifiants sont bons, sinon None."""
    zone = st.empty()
    with zone.container():
        st.title("🛒 Market+ · Pilotage multi-sites")
        st.caption("Ventes, stocks et consommation énergétique de tous les magasins.")
        with st.form("form_connexion"):
            identifiant = st.text_input("Identifiant", key="login_identifiant")
            mdp = st.text_input("Mot de passe", type="password", key="login_mdp")
            envoye = st.form_submit_button("Se connecter", type="primary")
    if not envoye:
        return None
    utilisateur = auth.authentifier(identifiant, mdp)
    if utilisateur is None:
        st.error("Identifiant ou mot de passe incorrect.")
        return None
    st.session_state["utilisateur"] = utilisateur
    zone.empty()
    return utilisateur


def deconnecter():
    """Ferme la session de l'utilisateur."""
    st.session_state.pop("utilisateur", None)


def barre_laterale(utilisateur):
    """Barre latérale : utilisateur, choix des magasins et de la période. Renvoie (magasins, debut, fin)."""
    with st.sidebar:
        st.markdown(f"### 👤 {utilisateur['nom_affiche']}")
        st.caption(permissions.LIBELLES_ROLES[utilisateur["role"]])
        st.divider()

        referentiel = charger_magasins()
        noms = dict(zip(referentiel["id"].astype(int), referentiel["nom"]))
        autorises = permissions.magasins_autorises(utilisateur)
        if autorises is None:
            selection = st.multiselect("Magasins", list(noms), default=list(noms), format_func=noms.get, key="filtre_magasins")
        else:
            st.markdown(f"**Magasin :** {noms[autorises[0]]}")
            selection = autorises
        magasins = permissions.filtrer_magasins(utilisateur, selection)

        premier, dernier = db.periode_disponible()
        periode = st.date_input("Période", value=(max(premier, dernier - timedelta(days=29)), dernier),
                                min_value=premier, max_value=dernier, format="DD/MM/YYYY")
        st.divider()
        st.button("Se déconnecter", on_click=deconnecter)

    if len(periode) != 2:
        return magasins, None, None
    return magasins, periode[0], periode[1]


def onglet_synthese(magasins, debut, fin):
    """Indicateurs clés, évolution du CA et comparaison des magasins."""
    ventes = charger_ventes(magasins, debut, fin)
    energie = charger_energie(magasins, debut, fin)
    debut_prec, fin_prec = kpis.periode_precedente(debut, fin)
    indicateurs = kpis.kpis_synthese(
        ventes, energie, charger_frequentation(magasins, debut, fin),
        charger_ventes(magasins, debut_prec, fin_prec), charger_energie(magasins, debut_prec, fin_prec),
        charger_frequentation(magasins, debut_prec, fin_prec),
    )
    referentiel = charger_magasins()
    if magasins is not None:
        referentiel = referentiel[referentiel["id"].isin(magasins)]
    views.vue_synthese(indicateurs, kpis.ca_par_jour(ventes), kpis.tendance_ca(ventes),
                       kpis.rentabilite_par_magasin(ventes, energie, referentiel))


def onglet_ventes(magasins, debut, fin):
    """Analyse des ventes : par jour, par heure, par produit et par catégorie."""
    ventes = charger_ventes(magasins, debut, fin)
    views.vue_ventes(kpis.ca_par_jour(ventes), kpis.ca_par_heure(ventes), kpis.matrice_jour_heure(ventes),
                     kpis.top_produits(ventes), kpis.ca_par_categorie(ventes))


def onglet_stocks(magasins, debut, fin):
    """Alertes de stock à la fin de la période (le rythme des ventes sert à estimer la couverture)."""
    stocks = charger_stocks(magasins, fin)
    ventes = charger_ventes(magasins, debut, fin)
    views.vue_stocks(kpis.alertes_stock(stocks, ventes), kpis.stock_par_categorie(stocks))


def onglet_energie(magasins, debut, fin, voit_les_ventes):
    """Consommation électrique ; la comparaison avec le CA est réservée à ceux qui voient les ventes."""
    energie = charger_energie(magasins, debut, fin)
    ventes = charger_ventes(magasins, debut, fin) if voit_les_ventes else charger_ventes((), debut, fin)
    ca_energie = kpis.ca_vs_energie(ventes, energie)
    if not voit_les_ventes:
        st.caption("La comparaison avec le chiffre d'affaires est réservée aux comptes ayant accès aux ventes.")
    views.vue_energie(kpis.energie_par_heure(energie), kpis.energie_par_jour(energie),
                      ca_energie, kpis.correlation_ca_energie(ca_energie))


def main():
    """Point d'entrée : connexion, barre latérale puis un onglet par droit de l'utilisateur."""
    st.set_page_config(page_title="Market+ · Pilotage multi-sites", page_icon="🛒", layout="wide")
    views.appliquer_style()
    if not db.base_prete():
        st.error("La base de données est vide. Lancez d'abord l'import PHP :")
        st.code("C:\\xampp\\php\\php.exe ingestion/generer_csv_exemple.php\nC:\\xampp\\php\\php.exe ingestion/import_csv.php")
        return
    auth.initialiser_utilisateurs()
    theme.enregistrer_magasins(charger_magasins()["nom"])

    utilisateur = st.session_state.get("utilisateur") or formulaire_connexion()
    if utilisateur is None:
        return

    magasins, debut, fin = barre_laterale(utilisateur)
    if debut is None:
        st.info("Choisissez la date de fin de la période dans la barre latérale.")
        return
    views.afficher_entete(utilisateur, debut, fin)

    onglets = permissions.onglets_autorises(utilisateur)
    if not onglets:
        views.afficher_message_vide("Aucun onglet n'est accessible avec ce compte : contactez un administrateur.")
        return
    voit_les_ventes = "ventes" in onglets
    for onglet, conteneur in zip(onglets, st.tabs([permissions.ONGLETS[o] for o in onglets])):
        with conteneur:
            if onglet == "synthese":
                onglet_synthese(magasins, debut, fin)
            elif onglet == "ventes":
                onglet_ventes(magasins, debut, fin)
            elif onglet == "stocks":
                onglet_stocks(magasins, debut, fin)
            elif onglet == "energie":
                onglet_energie(magasins, debut, fin, voit_les_ventes)
            elif onglet == "administration":
                page_administration(utilisateur)


main()
