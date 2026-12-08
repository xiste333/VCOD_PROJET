<?php

declare(strict_types=1);

require __DIR__ . '/config.php';

/**
 * Charge un script SQL de données fictives dans la base (alternative aux CSV) :
 *   php ingestion/charger_sql.php [--fichier=database/donnees_fictives.sql] [--db=chemin]
 */
function main(): int
{
    $options = getopt('', ['fichier:', 'db:']);
    $fichier = $options['fichier'] ?? RACINE . '/database/donnees_fictives.sql';
    if (!is_file($fichier)) {
        fwrite(STDERR, "Fichier SQL introuvable : $fichier\n");
        return 2;
    }
    $pdo = Database::ouvrir($options['db'] ?? cheminBase());
    $pdo->exec((string) file_get_contents($fichier));
    echo "Script chargé : $fichier\n";
    foreach (Database::compter($pdo) as $table => $nombre) {
        printf("  %-14s %8d\n", $table, $nombre);
    }
    return 0;
}

exit(main());
