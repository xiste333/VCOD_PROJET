<?php

declare(strict_types=1);

require_once dirname(__DIR__) . '/config.php';

/**
 * Échappe une valeur avant de l'afficher dans la page (protection contre le XSS).
 */
function e(mixed $valeur): string
{
    return htmlspecialchars((string) $valeur, ENT_QUOTES, 'UTF-8');
}

/**
 * Vérifie le jeton et le fichier envoyé, le copie dans data/uploads/ puis l'importe.
 * Renvoie [rapport d'import ou null, message d'erreur ou null].
 */
function traiterEnvoi(string $jeton): array
{
    if ($jeton === '') {
        return [null, "Envoi refusé : la variable d'environnement IMPORT_TOKEN n'est pas définie sur le serveur."];
    }
    if (!hash_equals($jeton, (string) ($_POST['jeton'] ?? ''))) {
        return [null, "Jeton d'accès incorrect."];
    }
    $fichier = $_FILES['fichier'] ?? null;
    if (!$fichier || $fichier['error'] !== UPLOAD_ERR_OK) {
        return [null, 'Aucun fichier reçu (ou fichier de plus de 5 Mo).'];
    }
    if ($fichier['size'] > TAILLE_MAX_UPLOAD) {
        return [null, 'Fichier trop volumineux (5 Mo maximum).'];
    }
    $nom = basename((string) $fichier['name']);
    if (Importer::typeFichier($nom) === null) {
        return [null, 'Nom de fichier non reconnu : magasins.csv, produits.csv, ventes_AAAA-MM-JJ.csv, stocks_… ou energie_…'];
    }
    if (str_contains((string) file_get_contents($fichier['tmp_name'], false, null, 0, 4096), "\0")) {
        return [null, "Le fichier n'est pas un fichier texte CSV."];
    }
    if (!is_dir(DOSSIER_UPLOADS)) {
        mkdir(DOSSIER_UPLOADS, 0775, true);
    }
    $destination = DOSSIER_UPLOADS . '/' . $nom;
    move_uploaded_file($fichier['tmp_name'], $destination);
    $importer = new Importer(Database::ouvrir(cheminBase()));
    return [$importer->importer($destination), null];
}

/**
 * Renvoie les 20 derniers imports (ou une liste vide si la base n'existe pas encore).
 */
function derniersImports(): array
{
    if (!is_file(cheminBase())) {
        return [];
    }
    return Database::ouvrir(cheminBase())
        ->query('SELECT fichier, type, lignes_ok, lignes_rejetees, statut, date_import FROM imports ORDER BY id DESC LIMIT 20')
        ->fetchAll();
}

$jeton = trim((string) getenv('IMPORT_TOKEN'));
$rapport = null;
$erreur = null;
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    [$rapport, $erreur] = traiterEnvoi($jeton);
}
$imports = derniersImports();
?>
<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Market+ · Import des fichiers CSV</title>
    <style>
        body { font-family: system-ui, sans-serif; background: #f5f6f8; color: #191919; margin: 0; padding: 2rem; }
        main { max-width: 860px; margin: auto; }
        .carte { background: #fff; border-radius: 10px; padding: 1.5rem; margin-bottom: 1.5rem; box-shadow: 0 1px 3px #0001; }
        label { display: block; margin: .8rem 0 .3rem; font-weight: 600; }
        input { font-size: 1rem; }
        button { margin-top: 1rem; background: #1b64be; color: #fff; border: 0; border-radius: 6px; padding: .6rem 1.2rem; font-size: 1rem; cursor: pointer; }
        button:disabled { background: #9aa5b5; }
        .erreur { background: #fde7e7; color: #a11; padding: .8rem; border-radius: 6px; }
        .ok { background: #e3f6ec; color: #145c32; padding: .8rem; border-radius: 6px; }
        table { width: 100%; border-collapse: collapse; font-size: .9rem; }
        th, td { text-align: left; padding: .4rem; border-bottom: 1px solid #eee; }
    </style>
</head>
<body>
<main>
    <h1>Market+ · Import des fichiers CSV</h1>

    <div class="carte">
        <?php if ($jeton === ''): ?>
            <p class="erreur">Envois désactivés : définissez la variable d'environnement IMPORT_TOKEN avant de lancer le serveur.</p>
        <?php endif; ?>
        <?php if ($erreur): ?>
            <p class="erreur"><?= e($erreur) ?></p>
        <?php endif; ?>
        <?php if ($rapport): ?>
            <p class="<?= $rapport['statut'] === 'rejete' ? 'erreur' : 'ok' ?>">
                <?= e($rapport['fichier']) ?> : <?= e($rapport['statut']) ?> —
                <?= e($rapport['lignes_ok']) ?> ligne(s) importée(s), <?= e($rapport['lignes_rejetees']) ?> rejetée(s).
                <?php if ($rapport['colonnes_supprimees']): ?>
                    <br>Colonnes supprimées (RGPD) : <?= e(implode(', ', $rapport['colonnes_supprimees'])) ?>
                <?php endif; ?>
                <?php if ($rapport['message']): ?>
                    <br><?= e($rapport['message']) ?>
                <?php endif; ?>
            </p>
        <?php endif; ?>

        <form method="post" enctype="multipart/form-data">
            <label for="fichier">Fichier CSV (5 Mo maximum)</label>
            <input type="file" id="fichier" name="fichier" accept=".csv" required>
            <label for="jeton">Jeton d'accès</label>
            <input type="password" id="jeton" name="jeton" required>
            <br><button type="submit" <?= $jeton === '' ? 'disabled' : '' ?>>Importer</button>
        </form>
    </div>

    <div class="carte">
        <h2>Derniers imports</h2>
        <table>
            <tr><th>Fichier</th><th>Type</th><th>Lignes OK</th><th>Rejetées</th><th>Statut</th><th>Date</th></tr>
            <?php foreach ($imports as $import): ?>
                <tr>
                    <td><?= e($import['fichier']) ?></td><td><?= e($import['type']) ?></td>
                    <td><?= e($import['lignes_ok']) ?></td><td><?= e($import['lignes_rejetees']) ?></td>
                    <td><?= e($import['statut']) ?></td><td><?= e($import['date_import']) ?></td>
                </tr>
            <?php endforeach; ?>
        </table>
    </div>
</main>
</body>
</html>
