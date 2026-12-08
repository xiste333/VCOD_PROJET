<?php

declare(strict_types=1);

final class Importer
{
    private array $magasins = [];
    private array $produits = [];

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
     * Importe un fichier CSV dans la base et renvoie un rapport :
     * lignes acceptées, lignes rejetées (avec le motif), colonnes supprimées (RGPD) et statut.
     * Le rapport est aussi enregistré dans la table imports.
     */
    public function importer(string $chemin): array
    {
        $rapport = [
            'fichier' => basename($chemin), 'type' => 'inconnu', 'lignes_ok' => 0, 'lignes_rejetees' => 0,
            'colonnes_supprimees' => [], 'statut' => 'rejete', 'message' => '', 'erreurs' => [],
        ];
        $type = self::typeFichier(basename($chemin));
        if ($type === null) {
            $rapport['message'] = 'Nom de fichier non reconnu.';
            $this->journaliser($rapport);
            return $rapport;
        }
        $rapport['type'] = $type;

        [$entetes, $lignes] = $this->lireCsv($chemin);
        $attendues = COLONNES_PAR_TYPE[$type];
        $rapport['colonnes_supprimees'] = array_values(array_diff($entetes, $attendues));
        $manquantes = array_diff($attendues, $entetes);
        if ($manquantes) {
            $rapport['lignes_rejetees'] = count($lignes);
            $rapport['message'] = 'Colonnes manquantes : ' . implode(', ', $manquantes);
            $this->journaliser($rapport);
            return $rapport;
        }

        $this->chargerReferences();
        $valides = [];
        foreach ($lignes as $numero => $ligne) {
            $resultat = $this->convertir($type, $ligne);
            if (is_string($resultat)) {
                $rapport['lignes_rejetees']++;
                $rapport['erreurs'][] = 'ligne ' . ($numero + 2) . ' : ' . $resultat;
            } else {
                $valides[] = $resultat;
            }
        }

        $this->pdo->beginTransaction();
        try {
            if ($type === 'ventes') {
                $this->enregistrerVentes($valides);
            } else {
                foreach ($valides as $ligne) {
                    $this->upsert($type, $ligne);
                }
            }
            $this->pdo->commit();
        } catch (Throwable $e) {
            $this->pdo->rollBack();
            throw $e;
        }

        $rapport['lignes_ok'] = count($valides);
        if ($rapport['lignes_rejetees'] === 0) {
            $rapport['statut'] = 'ok';
        } elseif ($rapport['lignes_ok'] > 0) {
            $rapport['statut'] = 'partiel';
        }
        $rapport['message'] = implode(' | ', array_slice($rapport['erreurs'], 0, 5));
        $this->journaliser($rapport);
        return $rapport;
    }

    /**
     * Lit un CSV : retire le BOM, convertit en UTF-8 si besoin, détecte le séparateur (, ou ;)
     * et normalise les en-têtes. Renvoie [en-têtes, lignes sous forme de tableaux associatifs].
     */
    private function lireCsv(string $chemin): array
    {
        $contenu = (string) file_get_contents($chemin);
        $contenu = preg_replace('/^\xEF\xBB\xBF/', '', $contenu);
        if (!mb_check_encoding($contenu, 'UTF-8')) {
            $contenu = mb_convert_encoding($contenu, 'UTF-8', 'Windows-1252');
        }
        $lignes = preg_split('/\r\n|\n|\r/', trim($contenu));
        $separateur = substr_count($lignes[0], ';') > substr_count($lignes[0], ',') ? ';' : ',';
        $entetes = array_map([self::class, 'normaliserEntete'], str_getcsv(array_shift($lignes), $separateur, '"', ''));

        $donnees = [];
        foreach ($lignes as $ligne) {
            if (trim($ligne) === '') {
                continue;
            }
            $valeurs = array_slice(str_getcsv($ligne, $separateur, '"', ''), 0, count($entetes));
            $donnees[] = array_combine($entetes, array_pad($valeurs, count($entetes), ''));
        }
        return [$entetes, $donnees];
    }

    /**
     * Met un en-tête au format attendu : « Coût (€) » → cout_eur, « id_magasin » → magasin_id.
     */
    public static function normaliserEntete(string $entete): string
    {
        $entete = mb_strtolower(trim($entete));
        $entete = strtr($entete, [
            'é' => 'e', 'è' => 'e', 'ê' => 'e', 'à' => 'a', 'â' => 'a', 'ô' => 'o',
            'û' => 'u', 'ù' => 'u', 'î' => 'i', 'ç' => 'c', '€' => 'eur', '²' => '2',
        ]);
        $entete = trim((string) preg_replace('/[^a-z0-9]+/', '_', $entete), '_');
        return ALIAS[$entete] ?? $entete;
    }

    /**
     * Charge la liste des magasins et des produits existants (pour vérifier les clés étrangères).
     */
    private function chargerReferences(): void
    {
        $this->magasins = array_flip($this->pdo->query('SELECT id FROM magasins')->fetchAll(PDO::FETCH_COLUMN));
        $this->produits = array_flip($this->pdo->query('SELECT id FROM produits')->fetchAll(PDO::FETCH_COLUMN));
    }

    /**
     * Valide et convertit une ligne selon son type.
     * Renvoie la ligne propre (seulement les colonnes de la liste blanche) ou un message d'erreur.
     */
    private function convertir(string $type, array $l): array|string
    {
        $ligne = match ($type) {
            'magasins' => [
                'id' => self::entier($l['id'], 1), 'nom' => trim($l['nom']), 'ville' => trim($l['ville']),
                'surface_m2' => self::nombre($l['surface_m2'], 0.01),
            ],
            'produits' => [
                'id' => self::entier($l['id'], 1), 'nom' => trim($l['nom']), 'categorie' => trim($l['categorie']),
                'prix_achat' => self::nombre($l['prix_achat']), 'prix_vente' => self::nombre($l['prix_vente']),
            ],
            'ventes' => [
                'ticket_id' => trim($l['ticket_id']), 'date' => self::date($l['date']), 'heure' => self::heure($l['heure']),
                'magasin_id' => self::entier($l['magasin_id'], 1), 'produit_id' => self::entier($l['produit_id'], 1),
                'quantite' => self::entier($l['quantite'], 1), 'prix_unitaire' => self::nombre($l['prix_unitaire']),
            ],
            'stocks' => [
                'date' => self::date($l['date']), 'magasin_id' => self::entier($l['magasin_id'], 1),
                'produit_id' => self::entier($l['produit_id'], 1), 'quantite' => self::entier($l['quantite'], 0),
                'seuil_alerte' => self::entier($l['seuil_alerte'], 0),
            ],
            'energie' => [
                'date' => self::date($l['date']), 'heure' => self::heure($l['heure']),
                'magasin_id' => self::entier($l['magasin_id'], 1),
                'kwh' => self::nombre($l['kwh']), 'cout_eur' => self::nombre($l['cout_eur']),
            ],
        };

        foreach ($ligne as $colonne => $valeur) {
            if ($valeur === null || $valeur === '') {
                return "valeur invalide pour « $colonne » (" . ($l[$colonne] ?? '') . ')';
            }
        }
        if (isset($ligne['magasin_id']) && !isset($this->magasins[$ligne['magasin_id']])) {
            return "magasin inconnu ({$ligne['magasin_id']})";
        }
        if (isset($ligne['produit_id']) && !isset($this->produits[$ligne['produit_id']])) {
            return "produit inconnu ({$ligne['produit_id']})";
        }
        return $ligne;
    }

    /**
     * Agrège les lignes de tickets par (date, heure, magasin, produit) puis les enregistre.
     * Les journées déjà présentes sont d'abord effacées : réimporter un fichier ne crée pas de doublon.
     * Les identifiants de tickets servent seulement à compter la fréquentation, ils ne sont pas stockés.
     */
    private function enregistrerVentes(array $lignes): void
    {
        $ventes = [];
        $tickets = [];
        $journees = [];
        foreach ($lignes as $l) {
            $cle = "{$l['date']}|{$l['heure']}|{$l['magasin_id']}|{$l['produit_id']}";
            $ventes[$cle]['quantite'] = ($ventes[$cle]['quantite'] ?? 0) + $l['quantite'];
            $ventes[$cle]['montant'] = ($ventes[$cle]['montant'] ?? 0) + $l['quantite'] * $l['prix_unitaire'];
            $tickets["{$l['date']}|{$l['heure']}|{$l['magasin_id']}"][$l['ticket_id']] = true;
            $journees["{$l['date']}|{$l['magasin_id']}"] = [$l['date'], $l['magasin_id']];
        }

        foreach ($journees as [$date, $magasin]) {
            $this->pdo->prepare('DELETE FROM ventes WHERE date = ? AND magasin_id = ?')->execute([$date, $magasin]);
            $this->pdo->prepare('DELETE FROM frequentation WHERE date = ? AND magasin_id = ?')->execute([$date, $magasin]);
        }

        $requete = $this->pdo->prepare('INSERT INTO ventes (date, heure, magasin_id, produit_id, quantite, prix_unitaire) VALUES (?, ?, ?, ?, ?, ?)');
        foreach ($ventes as $cle => $v) {
            [$date, $heure, $magasin, $produit] = explode('|', $cle);
            $requete->execute([$date, (int) $heure, (int) $magasin, (int) $produit, $v['quantite'], round($v['montant'] / $v['quantite'], 4)]);
        }

        $requete = $this->pdo->prepare('INSERT INTO frequentation (date, heure, magasin_id, nb_tickets) VALUES (?, ?, ?, ?)');
        foreach ($tickets as $cle => $liste) {
            [$date, $heure, $magasin] = explode('|', $cle);
            $requete->execute([$date, (int) $heure, (int) $magasin, count($liste)]);
        }
    }

    /**
     * Insère une ligne, ou la met à jour si sa clé primaire existe déjà (UPSERT).
     */
    private function upsert(string $table, array $ligne): void
    {
        $cles = [
            'magasins' => ['id'], 'produits' => ['id'], 'stocks' => ['date', 'magasin_id', 'produit_id'],
            'energie' => ['date', 'heure', 'magasin_id'],
        ][$table];
        $colonnes = array_keys($ligne);
        $miseAJour = array_map(fn ($c) => "$c = excluded.$c", array_diff($colonnes, $cles));
        $sql = "INSERT INTO $table (" . implode(', ', $colonnes) . ') VALUES (' . implode(', ', array_fill(0, count($colonnes), '?')) . ')'
            . ' ON CONFLICT (' . implode(', ', $cles) . ') DO UPDATE SET ' . implode(', ', $miseAJour);
        $this->pdo->prepare($sql)->execute(array_values($ligne));
    }

    /**
     * Enregistre le rapport d'un fichier dans la table imports (historique visible par l'admin).
     */
    private function journaliser(array $rapport): void
    {
        $this->pdo->prepare(
            'INSERT INTO imports (fichier, type, lignes_ok, lignes_rejetees, colonnes_supprimees, statut, message, date_import)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?)'
        )->execute([
            $rapport['fichier'], $rapport['type'], $rapport['lignes_ok'], $rapport['lignes_rejetees'],
            implode(', ', $rapport['colonnes_supprimees']), $rapport['statut'], $rapport['message'], date('c'),
        ]);
    }

    /**
     * Renvoie la date si elle est au format AAAA-MM-JJ et existe, sinon null.
     */
    private static function date(string $valeur): ?string
    {
        $valeur = trim($valeur);
        $date = DateTime::createFromFormat('!Y-m-d', $valeur);
        return ($date && $date->format('Y-m-d') === $valeur) ? $valeur : null;
    }

    /**
     * Renvoie l'entier s'il est valide et supérieur ou égal à $minimum, sinon null.
     */
    private static function entier(string $valeur, int $minimum): ?int
    {
        $nombre = filter_var(trim($valeur), FILTER_VALIDATE_INT);
        return ($nombre !== false && $nombre >= $minimum) ? $nombre : null;
    }

    /**
     * Renvoie l'heure (entier de 0 à 23) ou null.
     */
    private static function heure(string $valeur): ?int
    {
        $heure = self::entier($valeur, 0);
        return ($heure !== null && $heure <= 23) ? $heure : null;
    }

    /**
     * Renvoie le nombre décimal (virgule acceptée) s'il est supérieur ou égal à $minimum, sinon null.
     */
    private static function nombre(string $valeur, float $minimum = 0.0): ?float
    {
        $valeur = str_replace(',', '.', trim($valeur));
        return (is_numeric($valeur) && (float) $valeur >= $minimum) ? (float) $valeur : null;
    }
}
