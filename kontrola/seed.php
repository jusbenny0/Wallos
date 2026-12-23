<?php
// php seed.php <root>: users 1-5 differ in the global setting
$root = realpath($argv[1]);
require $root . '/tests/bootstrap.php';
require $root . '/includes/session_identity.php';
copy(wallos_test_database(), $root . '/db/wallos.db');
$db = new SQLite3($root . '/db/wallos.db');
$globals = [1 => 'none', 2 => 0, 3 => 1, 4 => 5, 5 => null];
$values = [-1, 0, 1, 3, null, ''];
$out = [];
$db->exec('DELETE FROM notification_settings');
foreach ($globals as $u => $g) {
    if ($u === 1) { $db->exec('DELETE FROM user'); }
    wallos_test_create_user($db, $u, "u$u");
    $db->exec("UPDATE user SET ical_token = 'tok$u' WHERE id = $u");
    $db->exec("INSERT OR IGNORE INTO household (id, name, user_id) VALUES (" . (800 + $u) . ", 'M', $u)");
    $db->exec("INSERT INTO payment_methods (id, name, icon, enabled, user_id) VALUES (" . (700 + $u) . ", 'P', '', 1, $u)");
    if ($g !== 'none') {
        $db->exec("INSERT INTO notification_settings (days, user_id) VALUES (" . ($g === null ? 'NULL' : $g) . ", $u)");
    }
    $db->exec("INSERT INTO email_notifications (enabled, smtp_address, smtp_port, smtp_username, smtp_password, from_email, encryption, user_id) VALUES (1, '127.0.0.1', 1, 'a', 'b', 'a@example.com', 'none', $u)");
    foreach ([1, 0] as $notify) {
        foreach ($values as $vi => $v) {
            for ($off = 0; $off <= 6; $off++) {
                $id = $u * 10000 + $notify * 1000 + $vi * 100 + $off;
                $st = $db->prepare("INSERT INTO subscriptions (id, user_id, name, price, currency_id, cycle, frequency, next_payment, inactive, notify, notify_days_before, payment_method_id, payer_user_id, category_id, notes, url)
                    VALUES ($id, $u, :n, 10, " . wallos_test_currency_id($u, 0) . ", 3, 1, :d, 0, $notify, :v, " . (700 + $u) . ", " . (800 + $u) . ", 1, '', '')");
                $st->bindValue(':n', "s$id");
                $st->bindValue(':d', date('Y-m-d', strtotime("+$off days")));
                if ($v === '') { $st->bindValue(':v', '', SQLITE3_TEXT); }
                else { $st->bindValue(':v', $v, $v === null ? SQLITE3_NULL : SQLITE3_INTEGER); }
                $st->execute();
            }
        }
    }
    session_id("sess$u" . 'x'); session_start();
    $_SESSION = ['loggedin' => true, 'username' => "u$u", 'userId' => $u, 'main_currency' => 1, 'csrf_token' => 'csrf'];
    wallos_session_bind_credentials($db);
    session_write_close();
}
$r = $db->query("SELECT DISTINCT notify_days_before v, typeof(notify_days_before) t FROM subscriptions");
while ($x = $r->fetchArray(SQLITE3_ASSOC)) { fwrite(STDERR, json_encode($x) . "\n"); }
