<?php
/**
 * FamDrive cPanel HTTPS Storage Bridge.
 *
 * Upload this file to public_html/famdrive_storage.php on your cPanel server
 * and set TOKEN below to match Render's HTTP_STORAGE_TOKEN env var.
 */

declare(strict_types=1);

const TOKEN = 'REPLACE_WITH_HTTP_STORAGE_TOKEN';
const DATA_DIR = __DIR__ . '/../famdrive_data';

function json_error(int $status, string $message): never
{
    http_response_code($status);
    header('Content-Type: application/json');
    echo json_encode(['error' => $message]);
    exit;
}

function bearer_token(): string
{
    $custom = $_SERVER['HTTP_X_FAMDRIVE_TOKEN'] ?? '';
    if ($custom !== '') {
        return trim($custom);
    }
    $header = $_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '';
    if (preg_match('/^Bearer\s+(.+)$/i', $header, $matches) === 1) {
        return trim($matches[1]);
    }
    return '';
}

$expected = getenv('FAMDRIVE_STORAGE_TOKEN') ?: TOKEN;
$provided = bearer_token();
if ($expected === '' || $expected === 'REPLACE_WITH_HTTP_STORAGE_TOKEN' || !hash_equals($expected, $provided)) {
    json_error(401, 'Unauthorized');
}

if (isset($_GET['health'])) {
    if (!is_dir(DATA_DIR)) {
        @mkdir(DATA_DIR, 0750, true);
    }
    if (!is_dir(DATA_DIR) || !is_writable(DATA_DIR)) {
        json_error(500, 'Storage directory not writable');
    }
    http_response_code(200);
    header('Content-Type: application/json');
    echo json_encode(['ok' => true]);
    exit;
}

$key = (string)($_GET['key'] ?? '');
$pattern = '#^famdrive/(?:users/[0-9a-f-]{36}/(?:Photos|Videos|Documents|Other)|shared/(?:family_photos|family_documents|family_memories))/[0-9a-f-]{36}\.[a-z0-9]{1,8}$#';
if (preg_match($pattern, $key) !== 1) {
    json_error(400, 'Invalid storage key');
}

if (!is_dir(DATA_DIR)) {
    if (!mkdir(DATA_DIR, 0750, true) && !is_dir(DATA_DIR)) {
        json_error(500, 'Could not initialize storage directory');
    }
    @file_put_contents(DATA_DIR . '/.htaccess', "Require all denied\nDeny from all\n");
}

$path = DATA_DIR . '/' . $key;
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

if ($method === 'PUT') {
    $dir = dirname($path);
    if (!is_dir($dir) && !mkdir($dir, 0750, true) && !is_dir($dir)) {
        json_error(500, 'Could not create target directory');
    }
    $in = fopen('php://input', 'rb');
    $out = fopen($path, 'wb');
    if ($in === false || $out === false) {
        json_error(500, 'Could not open streams');
    }
    $written = stream_copy_to_stream($in, $out);
    fclose($in);
    fclose($out);
    if ($written === false) {
        @unlink($path);
        json_error(500, 'Write failed');
    }
    http_response_code(201);
    header('Content-Type: application/json');
    echo json_encode(['bytes' => $written]);
    exit;
}

if ($method === 'HEAD') {
    if (!is_file($path)) {
        http_response_code(404);
        exit;
    }
    $size = filesize($path);
    header('Content-Length: ' . ($size === false ? 0 : $size));
    http_response_code(200);
    exit;
}

if ($method === 'GET') {
    if (!is_file($path)) {
        json_error(404, 'Object not found');
    }
    $size = filesize($path);
    header('Content-Type: application/octet-stream');
    if ($size !== false) {
        header('Content-Length: ' . $size);
    }
    readfile($path);
    exit;
}

if ($method === 'DELETE') {
    if (is_file($path)) {
        @unlink($path);
    }
    http_response_code(200);
    header('Content-Type: application/json');
    echo json_encode(['deleted' => true]);
    exit;
}

json_error(405, 'Method not allowed');
