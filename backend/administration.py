import pandas as pd
import streamlit as st

from backend import auth, db
from backend.permissions import DOMAINES, LIBELLES_DOMAINES, LIBELLES_ROLES, ROLES, peut_administrer


def executer(action, message):
    """Lance une action d'administration : affiche l'erreur éventuelle, sinon recharge la page avec un message."""
    try:
        action()
    except ValueError as erreur:
        st.error(str(erreur))
    else:
        st.session_state["admin_message"] = message
        st.rerun()


def choix_droits(prefixe, noms_magasins, role="employe", magasin=None, domaine=None):
    """Listes déroulantes rôle / magasin / domaine ; renvoie les trois valeurs choisies."""
    options_magasins = [None, *noms_magasins]
    options_domaines = [None, *DOMAINES]
    role = st.selectbox("Rôle", ROLES, index=ROLES.index(role), format_func=LIBELLES_ROLES.get, key=f"{prefixe}_role")
    magasin = st.selectbox(
        "Magasin (responsable / employé)", options_magasins,
        index=options_magasins.index(magasin) if magasin in options_magasins else 0,
        format_func=lambda m: "—" if m is None else noms_magasins[m], key=f"{prefixe}_magasin",
    )
    domaine = st.selectbox(
        "Domaine (employé)", options_domaines,
        index=options_domaines.index(domaine) if domaine in options_domaines else 0,
        format_func=lambda d: "—" if d is None else LIBELLES_DOMAINES[d], key=f"{prefixe}_domaine",
    )
    return role, magasin, domaine


def formulaire_creation(noms_magasins):
    """Formulaire de création d'un compte."""
    st.markdown("#### ➕ Créer un compte")
    with st.form("admin_creation", clear_on_submit=True):
        identifiant = st.text_input("Identifiant", placeholder="ex. caisse.pau")
        nom = st.text_input("Nom affiché", placeholder="ex. Caisse Pau")
        mdp = st.text_input("Mot de passe provisoire", type="password", help="8 caractères minimum.")
        role, magasin, domaine = choix_droits("creation", noms_magasins)
        envoye = st.form_submit_button("Créer le compte", type="primary")
    if envoye:
        executer(lambda: auth.creer_utilisateur(identifiant, nom, mdp, role, magasin, domaine),
                 f"Compte « {identifiant} » créé.")


def formulaire_modification(utilisateurs, utilisateur_courant, noms_magasins):
    """Modification des droits, activation, nouveau mot de passe et suppression d'un compte."""
    st.markdown("#### ✏️ Modifier un compte")
    comptes = dict(zip(utilisateurs["id"], utilisateurs["identifiant"]))
    id_choisi = st.selectbox("Compte", list(comptes), format_func=comptes.get, key="admin_compte")
    compte = utilisateurs[utilisateurs["id"] == id_choisi].iloc[0]
    magasin = None if pd.isna(compte["magasin_id"]) else int(compte["magasin_id"])

    with st.form(f"admin_droits_{id_choisi}"):
        nom = st.text_input("Nom affiché", value=compte["nom_affiche"])
        role, magasin, domaine = choix_droits(f"modif_{id_choisi}", noms_magasins, compte["role"], magasin, compte["domaine"])
        actif = st.checkbox("Compte actif", value=bool(compte["actif"]))
        envoye = st.form_submit_button("Enregistrer les droits")
    if envoye:
        executer(lambda: auth.modifier_utilisateur(int(id_choisi), nom, role, magasin, domaine, actif),
                 f"Droits de « {compte['identifiant']} » enregistrés.")

    with st.form(f"admin_mdp_{id_choisi}", clear_on_submit=True):
        nouveau = st.text_input("Nouveau mot de passe", type="password")
        envoye = st.form_submit_button("Réinitialiser le mot de passe")
    if envoye:
        executer(lambda: auth.changer_mot_de_passe(int(id_choisi), nouveau), "Mot de passe modifié.")

    confirmation = st.checkbox(f"Je confirme la suppression de « {compte['identifiant']} »", key=f"admin_confirm_{id_choisi}")
    if st.button("Supprimer le compte", disabled=not confirmation, key=f"admin_suppr_{id_choisi}"):
        executer(lambda: auth.supprimer_utilisateur(int(id_choisi), utilisateur_courant["id"]),
                 f"Compte « {compte['identifiant']} » supprimé.")


def page_administration(utilisateur_courant):
    """Page réservée aux administrateurs : comptes utilisateurs et historique des imports CSV."""
    if not peut_administrer(utilisateur_courant):
        st.error("Accès réservé aux administrateurs.")
        return
    if "admin_message" in st.session_state:
        st.success(st.session_state.pop("admin_message"))

    magasins = db.charger_magasins()
    noms_magasins = dict(zip(magasins["id"].astype(int), magasins["nom"]))
    utilisateurs = auth.lister_utilisateurs()

    st.subheader("👥 Utilisateurs")
    tableau = pd.DataFrame({
        "Identifiant": utilisateurs["identifiant"],
        "Nom": utilisateurs["nom_affiche"],
        "Rôle": utilisateurs["role"].map(LIBELLES_ROLES),
        "Magasin": utilisateurs["magasin_id"].map(noms_magasins).fillna("Tous"),
        "Domaine": utilisateurs["domaine"].map(LIBELLES_DOMAINES).fillna("Tous"),
        "Actif": utilisateurs["actif"].astype(bool),
    })
    st.dataframe(tableau, hide_index=True, width="stretch")

    gauche, droite = st.columns(2, gap="large")
    with gauche:
        formulaire_creation(noms_magasins)
    with droite:
        formulaire_modification(utilisateurs, utilisateur_courant, noms_magasins)

    st.divider()
    st.subheader("📥 Historique des imports CSV")
    st.dataframe(db.charger_imports(), hide_index=True, width="stretch")
