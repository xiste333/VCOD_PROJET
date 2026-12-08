<?php

declare(strict_types=1);

final class Database
{
    /**
     * Ouvre la base SQLite (la crée si besoin), active le mode WAL et les clés
     * étrangères, puis crée les tables de schema.sql si elles n'existent pas.
     */
    public static function ouvrir(string $chemin): PDO
    {
        if (!is_dir(dirname($chemin))) {
            mkdir(dirname($chemin), 0775, true);
        }
        $pdo = new PDO('sqlite:' . $chemin, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]);
        $pdo->exec('PRAGMA busy_timeout = 5000');
        $pdo->exec('PRAGMA journal_mode = WAL');
        $pdo->exec('PRAGMA foreign_keys = ON');
        $pdo->exec(file_get_contents(dirname(__DIR__) . '/schema.sql'));
        return $pdo;
    }

    /**
     * Renvoie le nombre de lignes de chaque table de données.
     */
    public static function compter(PDO $pdo): array
    {
        $comptes = [];
        foreach (['magasins', 'produits', 'ventes', 'frequentation', 'stocks', 'energie', 'imports'] as $table) {
            $comptes[$table] = (int) $pdo->query("SELECT COUNT(*) FROM $table")->fetchColumn();
        }
        return $comptes;
    }
}
