import matplotlib.pyplot as plt
import streamlit as st

from frontend import charts
from frontend.theme import appliquer_theme_graphique, format_euros


def appliquer_style():
    """Applique le thème des graphiques.

    TODO (Mickael) : CSS de la page (cartes KPI, en-tête, badges).
    """
    appliquer_theme_graphique()


def afficher_figure(fig):
    """Affiche une figure en pleine largeur puis la ferme pour libérer la mémoire."""
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def afficher_a_faire(nom_onglet):
    """Message provisoire pour un onglet pas encore développé."""
    st.info(f"🚧 Onglet {nom_onglet} : à développer.")


def vue_synthese(kpis, ca_jour):
    """Onglet Synthèse : trois indicateurs et l'évolution du chiffre d'affaires.

    TODO (Mickael) : cartes énergie, évolutions (deltas), points clés, graphique de rentabilité.
    """
    colonnes = st.columns(3)
    colonnes[0].metric("Chiffre d'affaires", format_euros(kpis["ca"]))
    colonnes[1].metric("Marge brute", format_euros(kpis["marge"]))
    colonnes[2].metric("Articles vendus", kpis["articles"])
    afficher_figure(charts.fig_ca_par_jour(ca_jour))
