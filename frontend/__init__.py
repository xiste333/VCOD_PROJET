"""Interface du tableau de bord : thème, graphiques (matplotlib/seaborn) et vues Streamlit.

Le frontend ne lit jamais la base : il reçoit des DataFrames déjà calculés
par le backend (colonnes exactes du contrat, §4).
"""
