<?php

declare(strict_types=1);

require __DIR__ . '/config.php';

const MAGASINS = [
    [1, 'Pau Centre', 'Pau', 850],
    [2, 'Bayonne Port', 'Bayonne', 1200],
    [3, 'Tarbes Arsenal', 'Tarbes', 650],
];

const PRODUITS = [
    [1, 'Pâtes coquillettes 500 g', 'Épicerie', 0.89, 1.29],
    [2, 'Riz basmati 1 kg', 'Épicerie', 2.05, 2.95],
    [3, 'Café moulu 250 g', 'Épicerie', 2.39, 3.49],
    [4, "Huile d'olive vierge 1 L", 'Épicerie', 6.80, 8.90],
    [5, 'Biscuits petit-beurre', 'Épicerie', 1.10, 1.85],
    [6, 'Eau minérale 6 x 1.5 L', 'Boissons', 2.30, 3.20],
    [7, "Jus d'orange 1 L", 'Boissons', 1.55, 2.45],
    [8, 'Soda cola 1.5 L', 'Boissons', 1.30, 1.99],
    [9, 'Bière blonde 6 x 25 cl', 'Boissons', 3.95, 5.49],
    [10, 'Vin rouge Madiran 75 cl', 'Boissons', 5.40, 8.50],
    [11, 'Lait demi-écrémé 1 L', 'Frais', 0.89, 1.15],
    [12, 'Yaourts nature x8', 'Frais', 1.45, 2.10],
    [13, 'Beurre doux 250 g', 'Frais', 2.05, 2.79],
    [14, 'Jambon de Bayonne 4 tranches', 'Frais', 3.15, 4.90],
    [15, 'Fromage Ossau-Iraty 200 g', 'Frais', 3.80, 5.60],
    [16, 'Œufs plein air x12', 'Frais', 2.95, 3.85],
    [17, 'Gel douche 250 ml', 'Hygiène', 1.45, 2.60],
    [18, 'Dentifrice 75 ml', 'Hygiène', 1.30, 2.30],
    [19, 'Shampooing 250 ml', 'Hygiène', 1.95, 3.40],
    [20, 'Papier toilette x12', 'Hygiène', 4.20, 5.90],
];

const SEUIL_ALERTE = 20;

/**
 * Renvoie un nombre aléatoire entre 0 et 1 (tirage reproductible grâce à mt_srand).
 */
function hasard(): float
{
    return mt_rand() / mt_getrandmax();
}

/**
 * Écrit un fichier CSV avec ses en-têtes.
 */
function ecrireCsv(string $chemin, array $entetes, array $lignes, string $separateur = ','): void
{
    $fichier = fopen($chemin, 'w');
    fputcsv($fichier, $entetes, $separateur, '"', '');
    foreach ($lignes as $ligne) {
        fputcsv($fichier, $ligne, $separateur, '"', '');
    }
    fclose($fichier);
}

/**
 * Heures d'ouverture : lundi–samedi 8h–19h, dimanche 9h–11h.
 */
function heuresOuverture(DateTime $jour): array
{
    return $jour->format('w') === '0' ? range(9, 11) : range(8, 19);
}

/**
 * Coefficient d'affluence selon l'heure : pic à midi et en fin de journée.
 */
function affluence(int $heure): float
{
    return match (true) {
        $heure === 12 => 1.8,
        $heure === 17, $heure === 18 => 1.7,
        $heure === 8, $heure === 19 => 0.6,
        default => 1.0,
    };
}

/**
 * Génère les tickets de caisse d'un magasin pour une journée.
 * Renvoie [lignes CSV, quantités vendues par produit].
 */
function genererVentes(array $magasin, DateTime $jour, int $numeroJour, int $nbJours): array
{
    [$idMagasin, , , $surface] = $magasin;
    $lignes = [];
    $vendus = [];
    $samedi = $jour->format('w') === '6' ? 1.3 : 1.0;
    $tendance = 1 + 0.15 * $numeroJour / $nbJours;
    foreach (heuresOuverture($jour) as $heure) {
        $nbTickets = (int) round(14 * $surface / 850 * affluence($heure) * $samedi * $tendance * (0.75 + 0.5 * hasard()));
        for ($t = 1; $t <= $nbTickets; $t++) {
            $ticket = sprintf('T%d-%s-%02d-%03d', $idMagasin, $jour->format('Ymd'), $heure, $t);
            $carte = hasard() < 0.4 ? 'FID-' . strtoupper(dechex(mt_rand(0x100000, 0xFFFFFF))) : '';
            for ($article = 0; $article < mt_rand(1, 4); $article++) {
                [$idProduit, , , , $prix] = PRODUITS[mt_rand(0, count(PRODUITS) - 1)];
                $quantite = mt_rand(1, 3);
                $lignes[] = [$ticket, $jour->format('Y-m-d'), $heure, $idMagasin, $idProduit, $quantite, $prix, $carte];
                $vendus[$idProduit] = ($vendus[$idProduit] ?? 0) + $quantite;
            }
        }
    }
    return [$lignes, $vendus];
}

/**
 * Génère les 24 relevés d'énergie d'un magasin pour une journée.
 * Tarbes a un équipement ancien : +35 % de consommation au m².
 */
function genererEnergie(array $magasin, DateTime $jour): array
{
    [$idMagasin, , , $surface] = $magasin;
    $ouvert = heuresOuverture($jour);
    $lignes = [];
    for ($heure = 0; $heure < 24; $heure++) {
        $kwh = $surface * 0.035;
        if (in_array($heure, $ouvert, true)) {
            $kwh += $surface * 0.055;
        }
        if ($idMagasin === 3) {
            $kwh *= 1.35;
        }
        $kwh = round($kwh * (0.9 + 0.2 * hasard()), 2);
        $tarif = ($heure >= 6 && $heure < 22) ? 0.2016 : 0.1528;
        $lignes[] = [$jour->format('Y-m-d'), $heure, $idMagasin, $kwh, round($kwh * $tarif, 2)];
    }
    return $lignes;
}

/**
 * Point d'entrée : php ingestion/generer_csv_exemple.php [--jours=60] [--fin=AAAA-MM-JJ] [--dossier=data/csv]
 * Les données sont reproductibles : mêmes options = mêmes fichiers.
 */
function main(): int
{
    $options = getopt('', ['jours:', 'fin:', 'dossier:']);
    $nbJours = (int) ($options['jours'] ?? 60);
    $fin = DateTime::createFromFormat('!Y-m-d', $options['fin'] ?? date('Y-m-d', strtotime('-1 day')));
    if ($nbJours < 1 || !$fin) {
        fwrite(STDERR, "Options invalides. Exemple : --jours=60 --fin=2026-12-05\n");
        return 2;
    }
    $dossier = isset($options['dossier']) ? RACINE . '/' . $options['dossier'] : DOSSIER_CSV;
    if (!is_dir($dossier)) {
        mkdir($dossier, 0775, true);
    }
    mt_srand(42);

    ecrireCsv("$dossier/magasins.csv", ['id', 'nom', 'ville', 'surface_m2'], MAGASINS);
    ecrireCsv("$dossier/produits.csv", ['id', 'nom', 'categorie', 'prix_achat', 'prix_vente'], PRODUITS);

    $stocks = [];
    foreach (MAGASINS as [$idMagasin]) {
        foreach (PRODUITS as [$idProduit]) {
            $stocks[$idMagasin][$idProduit] = 150;
        }
    }

    for ($numero = 0; $numero < $nbJours; $numero++) {
        $jour = (clone $fin)->modify('-' . ($nbJours - 1 - $numero) . ' day');
        $date = $jour->format('Y-m-d');
        $ventes = [];
        $energie = [];
        $photo = [];
        foreach (MAGASINS as $magasin) {
            $idMagasin = $magasin[0];
            [$lignes, $vendus] = genererVentes($magasin, $jour, $numero, $nbJours);
            $ventes = array_merge($ventes, $lignes);
            $energie = array_merge($energie, genererEnergie($magasin, $jour));
            foreach (PRODUITS as [$idProduit]) {
                $stock = max(0, $stocks[$idMagasin][$idProduit] - ($vendus[$idProduit] ?? 0));
                if (($numero + $idMagasin) % 4 === 0) {
                    $stock += 120;
                }
                if ($numero === $nbJours - 1 && ($idProduit + $idMagasin) % 9 === 0) {
                    $stock = $idProduit % 2 === 0 ? 0 : mt_rand(5, SEUIL_ALERTE);
                }
                $stocks[$idMagasin][$idProduit] = $stock;
                $photo[] = [$date, $idMagasin, $idProduit, $stock, SEUIL_ALERTE];
            }
        }
        if ($numero % 15 === 7) {
            $ventes[] = ['T-ERR-' . $numero, $date, 10, 1, 999, 1, 2.5, ''];
            $ventes[] = ['T-ERR-' . $numero, $date, 10, 1, 3, -2, 3.49, ''];
            $energie[] = ['2026-02-30', 3, 2, 12.5, 2.1];
        }
        ecrireCsv("$dossier/ventes_$date.csv",
            ['ticket_id', 'date', 'heure', 'magasin_id', 'produit_id', 'quantite', 'prix_unitaire', 'carte_fidelite'], $ventes);
        ecrireCsv("$dossier/stocks_$date.csv", ['date', 'magasin_id', 'produit_id', 'quantite', 'seuil_alerte'], $photo);
        ecrireCsv("$dossier/energie_$date.csv", ['date', 'heure', 'id_magasin', 'conso_kwh', 'cout'], $energie, ';');
    }

    printf("%d jours générés jusqu'au %s dans %s\n", $nbJours, $fin->format('Y-m-d'), $dossier);
    return 0;
}

exit(main());
