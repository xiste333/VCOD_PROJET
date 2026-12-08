from datetime import timedelta

import streamlit as st

from backend import auth, db, kpis, permissions
from frontend import views


def formulaire_connexion():
    """Affiche le formulaire de connexion ; renvoie l'utilisateur si les identifiants sont bons, sinon None."""
    zone = st.empty()
    with zone.container():
        st.title("🛒 Market+ · Pilotage multi-sites")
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
    """Barre latérale : utilisateur et période. Renvoie (magasins, debut, fin).

    TODO (Mathis) : choix des magasins (multiselect) pour le siège.
    """
    with st.sidebar:
        st.markdown(f"### 👤 {utilisateur['nom_affiche']}")
        st.caption(permissions.LIBELLES_ROLES[utilisateur["role"]])
        premier, dernier = db.periode_disponible()
        periode = st.date_input("Période", value=(max(premier, dernier - timedelta(days=29)), dernier),
                                min_value=premier, max_value=dernier, format="DD/MM/YYYY")
        st.button("Se déconnecter", on_click=deconnecter)
    magasins = permissions.filtrer_magasins(utilisateur, None)
    if len(periode) != 2:
        return magasins, None, None
    return magasins, periode[0], periode[1]


def main():
    """Point d'entrée : connexion, barre latérale puis un onglet par droit de l'utilisateur."""
    st.set_page_config(page_title="Market+ · Pilotage multi-sites", page_icon="🛒", layout="wide")
    views.appliquer_style()
    if not db.base_prete():
        st.error("La base est vide. Lancez : C:\\xampp\\php\\php.exe ingestion/charger_sql.php")
        return
    auth.initialiser_utilisateurs()

    utilisateur = st.session_state.get("utilisateur") or formulaire_connexion()
    if utilisateur is None:
        return
    magasins, debut, fin = barre_laterale(utilisateur)
    if debut is None:
        return

    onglets = permissions.onglets_autorises(utilisateur)
    for onglet, conteneur in zip(onglets, st.tabs([permissions.ONGLETS[o] for o in onglets])):
        with conteneur:
            if onglet == "synthese":
                ventes = db.charger_ventes(magasins, debut, fin)
                views.vue_synthese(kpis.kpis_synthese(ventes), kpis.ca_par_jour(ventes))
            else:
                views.afficher_a_faire(permissions.ONGLETS[onglet])


main()
