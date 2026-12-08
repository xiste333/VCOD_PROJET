<?php

declare(strict_types=1);

require __DIR__ . '/config.php';

/**
 * Liste les CSV d'un dossier dans l'ordre d'import : référentiels d'abord, puis fichiers datés.
 */
function listerFichiers(string $dossier): array
{
    $fichiers = array_filter(glob($dossier . '/*.csv') ?: [], fn ($f) => Importer::typeFichier(basename($f)) !== null);
    usort($fichiers, function ($a, $b) {
        $priorite = fn ($f) => in_array(Importer::typeFichier(basename($f)), ['magasins', 'produits'], true) ? 0 : 1;
        return [$priorite($a), basename($a)] <=> [$priorite($b), basename($b)];
    });
    return $fichiers;
}

/**
 * Point d'entrée en ligne de commande :
 *   php ingestion/import_csv.php [--dossier=data/csv] [--fichier=chemin] [--db=chemin] [--archiver]
 * Renvoie 0 si tout va bien, 1 si un fichier a été rejeté, 2 si les options sont incorrectes.
 */
function main(): int
{
    $options = getopt('', ['dossier:', 'fichier:', 'db:', 'archiver']);
    $base = $options['db'] ?? cheminBase();
    if (isset($options['fichier'])) {
        $fichiers = [$options['fichier']];
    } else {
        $dossier = $options['dossier'] ?? DOSSIER_CSV;
        if (!is_dir($dossier)) {
            fwrite(STDERR, "Dossier introuvable : $dossier\n");
            return 2;
        }
        $fichiers = listerFichiers($dossier);
    }

    $debut = microtime(true);
    $pdo = Database::ouvrir($base);
    $importer = new Importer($pdo);
    $rejets = 0;
    $total = ['ok' => 0, 'rejetees' => 0];

    foreach ($fichiers as $fichier) {
        if (!is_file($fichier)) {
            fwrite(STDERR, "Fichier introuvable : $fichier\n");
            return 2;
        }
        $rapport = $importer->importer($fichier);
        $total['ok'] += $rapport['lignes_ok'];
        $total['rejetees'] += $rapport['lignes_rejetees'];
        printf("%-28s %-8s %7d ok %4d rejetées  %s\n", $rapport['fichier'], $rapport['statut'],
            $rapport['lignes_ok'], $rapport['lignes_rejetees'], $rapport['message']);
        if ($rapport['statut'] === 'rejete') {
            $rejets++;
        } elseif (isset($options['archiver'])) {
            $archive = dirname($fichier) . '/traites';
            if (!is_dir($archive)) {
                mkdir($archive, 0775, true);
            }
            rename($fichier, $archive . '/' . basename($fichier));
        }
    }

    printf("\n%d fichier(s), %d lignes importées, %d rejetées en %.2f s\n",
        count($fichiers), $total['ok'], $total['rejetees'], microtime(true) - $debut);
    foreach (Database::compter($pdo) as $table => $nombre) {
        printf("  %-14s %8d\n", $table, $nombre);
    }
    return $rejets > 0 ? 1 : 0;
}

exit(main());
