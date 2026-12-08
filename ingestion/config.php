<?php

declare(strict_types=1);

date_default_timezone_set('Europe/Paris');

define('RACINE', dirname(__DIR__));
define('DOSSIER_CSV', RACINE . '/data/csv');
define('DOSSIER_UPLOADS', RACINE . '/data/uploads');
define('BASE_PAR_DEFAUT', RACINE . '/data/magasins.db');

const TAILLE_MAX_UPLOAD = 5 * 1024 * 1024;

const COLONNES_PAR_TYPE = [
    'magasins' => ['id', 'nom', 'ville', 'surface_m2'],
    'produits' => ['id', 'nom', 'categorie', 'prix_achat', 'prix_vente'],
    'ventes'   => ['ticket_id', 'date', 'heure', 'magasin_id', 'produit_id', 'quantite', 'prix_unitaire'],
    'stocks'   => ['date', 'magasin_id', 'produit_id', 'quantite', 'seuil_alerte'],
    'energie'  => ['date', 'heure', 'magasin_id', 'kwh', 'cout_eur'],
];

const ALIAS = [
    'id_magasin' => 'magasin_id', 'store_id' => 'magasin_id', 'magasin' => 'magasin_id',
    'id_produit' => 'produit_id', 'product_id' => 'produit_id', 'produit' => 'produit_id',
    'qte' => 'quantite', 'qty' => 'quantite', 'quantity' => 'quantite',
    'prix' => 'prix_unitaire', 'price' => 'prix_unitaire',
    'conso_kwh' => 'kwh', 'consommation_kwh' => 'kwh', 'consommation' => 'kwh',
    'cout' => 'cout_eur', 'cout_euros' => 'cout_eur', 'cost' => 'cout_eur',
    'seuil' => 'seuil_alerte', 'seuil_min' => 'seuil_alerte',
    'surface' => 'surface_m2', 'ticket' => 'ticket_id',
];

require_once __DIR__ . '/src/Database.php';
require_once __DIR__ . '/src/Importer.php';

/**
 * Chemin de la base : variable d'environnement DASHBOARD_DB, sinon data/magasins.db.
 */
function cheminBase(): string
{
    return getenv('DASHBOARD_DB') ?: BASE_PAR_DEFAUT;
}
