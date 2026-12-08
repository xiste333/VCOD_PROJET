<?php

declare(strict_types=1);

final class Importer
{
    public function __construct(private PDO $pdo)
    {
    }

    /**
     * Devine le type d'un fichier d'après le début de son nom (ventes_2026-12-01.csv → ventes).
     * Renvoie null si le nom n'est pas reconnu.
     */
    public static function typeFichier(string $nom): ?string
    {
        if (preg_match('/^(magasins|produits|ventes|stocks|energie)[^\/\\\\]*\.csv$/i', $nom, $m)) {
            return strtolower($m[1]);
        }
        return null;
    }

    /**
     * Importe un fichier CSV et renvoie un rapport [fichier, type, lignes_ok, statut, message].
     * Version de départ : seuls magasins.csv et produits.csv sont gérés, séparateur « , » uniquement.
     * TODO (Nikolas) : ventes (agrégation par heure + fréquentation), stocks, énergie (séparateur ;),
     * alias d'en-têtes, validation ligne par ligne, suppression RGPD des colonnes hors liste blanche,
     * journal dans la table imports.
     */
    public function importer(string $chemin): array
    {
        $type = self::typeFichier(basename($chemin));
        $rapport = ['fichier' => basename($chemin), 'type' => $type ?? 'inconnu', 'lignes_ok' => 0, 'statut' => 'rejete', 'message' => ''];
        if (!in_array($type, ['magasins', 'produits'], true)) {
            $rapport['message'] = 'Type de fichier pas encore géré.';
            return $rapport;
        }

        $fichier = fopen($chemin, 'r');
        $entetes = fgetcsv($fichier, null, ',', '"', '');
        $colonnes = COLONNES_PAR_TYPE[$type];
        $sql = "INSERT OR IGNORE INTO $type (" . implode(', ', $colonnes) . ') VALUES (' . implode(', ', array_fill(0, count($colonnes), '?')) . ')';
        $requete = $this->pdo->prepare($sql);
        while (($ligne = fgetcsv($fichier, null, ',', '"', '')) !== false) {
            $valeurs = array_combine($entetes, $ligne);
            $requete->execute(array_map(fn ($c) => $valeurs[$c], $colonnes));
            $rapport['lignes_ok']++;
        }
        fclose($fichier);
        $rapport['statut'] = 'ok';
        return $rapport;
    }
}
