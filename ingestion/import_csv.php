<?php

declare(strict_types=1);

require __DIR__ . '/config.php';

/**
 * Point d'entrée : php ingestion/import_csv.php [--dossier=data/csv]
 * Importe les CSV du dossier (référentiels d'abord) et affiche un rapport par fichier.
 * TODO (Nikolas) : options --fichier, --db, --archiver ; code retour ≠ 0 si un fichier est rejeté.
 */
function main(): int
{
    $options = getopt('', ['dossier:']);
    $dossier = $options['dossier'] ?? DOSSIER_CSV;
    $fichiers = glob($dossier . '/*.csv') ?: [];
    usort($fichiers, fn ($a, $b) => [!preg_match('/(magasins|produits)\.csv$/', $a), $a] <=> [!preg_match('/(magasins|produits)\.csv$/', $b), $b]);

    $importer = new Importer(Database::ouvrir(cheminBase()));
    foreach ($fichiers as $fichier) {
        $rapport = $importer->importer($fichier);
        printf("%-28s %-8s %6d lignes  %s\n", $rapport['fichier'], $rapport['statut'], $rapport['lignes_ok'], $rapport['message']);
    }
    return 0;
}

exit(main());
