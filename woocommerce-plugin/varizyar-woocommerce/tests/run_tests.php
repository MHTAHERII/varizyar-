<?php
/**
 * Standalone automated PHP tests for VarizYar WooCommerce Plugin (FR-26..30, FR-35).
 *
 * Run with:
 *   php woocommerce-plugin/varizyar-woocommerce/tests/run_tests.php
 */

declare(strict_types=1);

define( 'VARIZYAR_TESTING', true );

require_once __DIR__ . '/../includes/class-varizyar-currency.php';
require_once __DIR__ . '/../includes/class-varizyar-signature.php';
require_once __DIR__ . '/../includes/class-varizyar-webhook-processor.php';

$passed = 0;
$failed = 0;

function assert_same( $expected, $actual, string $label ): void {
	global $passed, $failed;
	if ( $expected === $actual ) {
		$passed++;
		echo "[PASS] {$label}\n";
	} else {
		$failed++;
		echo "[FAIL] {$label}: expected " . var_export( $expected, true ) . ', got ' . var_export( $actual, true ) . "\n";
	}
}

function assert_throws( callable $fn, string $expected_class, string $label ): void {
	global $passed, $failed;
	try {
		$fn();
		$failed++;
		echo "[FAIL] {$label}: expected exception {$expected_class}, none thrown\n";
	} catch ( Throwable $exc ) {
		if ( $exc instanceof $expected_class ) {
			$passed++;
			echo "[PASS] {$label}\n";
		} else {
			$failed++;
			echo "[FAIL] {$label}: expected {$expected_class}, got " . get_class( $exc ) . "\n";
		}
	}
}

/**
 * Minimal in-memory WooCommerce WC_Order test double.
 */
final class Mock_WC_Order {
	private int $id;
	public string $status = 'pending';
	public string $transaction_id = '';
	/** @var array<string,mixed> */
	public array $meta = array();
	/** @var list<string> */
	public array $notes = array();
	public int $save_count = 0;

	public function __construct( int $id, array $initial_meta = array() ) {
		$this->id   = $id;
		$this->meta = $initial_meta;
	}

	public function get_id(): int {
		return $this->id;
	}

	public function get_meta( string $key, bool $single = true ) {
		return $this->meta[ $key ] ?? '';
	}

	public function update_meta_data( string $key, $value ): void {
		$this->meta[ $key ] = $value;
	}

	public function set_transaction_id( string $tx ): void {
		$this->transaction_id = $tx;
	}

	public function save(): void {
		$this->save_count++;
	}

	public function has_status( array $statuses ): bool {
		return in_array( $this->status, $statuses, true );
	}

	public function update_status( string $new_status, string $note = '' ): void {
		$this->status = $new_status;
		if ( '' !== $note ) {
			$this->notes[] = $note;
		}
	}
}

// ---------------------------------------------------------------------------
// 1. FR-35 Currency Conversion Tests (Rial -> Toman with ceiling rounding)
// ---------------------------------------------------------------------------
assert_same( 500000, VarizYar_Currency::to_toman( 5000000, 'IRR' ), 'IRR exact multiple of 10 -> Toman' );
assert_same( 500001, VarizYar_Currency::to_toman( 5000001, 'IRR' ), 'IRR 5,000,001 rounds UP to 500,001 Toman' );
assert_same( 500001, VarizYar_Currency::to_toman( 5000009, 'IRR' ), 'IRR 5,000,009 rounds UP to 500,001 Toman' );
assert_same( 1, VarizYar_Currency::to_toman( 1, 'IRR' ), 'IRR 1 rounds UP to 1 Toman' );
assert_same( 500000, VarizYar_Currency::to_toman( 500000, 'IRT' ), 'IRT stays exact Toman' );
assert_same( 500000, VarizYar_Currency::to_toman( 500, 'IRHT' ), 'IRHT (thousand Toman) -> Toman' );
assert_same( 5001370, VarizYar_Currency::toman_to_rial( 500137 ), 'Toman -> Rial multiplication' );
assert_same( '۶۰۳۷-۹۹۱۱-۲۲۳۳-۴۴۵۵', VarizYar_Currency::to_persian_digits( VarizYar_Currency::format_card_number( '6037991122334455' ) ), 'Card formatting + Persian digits' );
assert_same( '****-****-****-4455', VarizYar_Currency::mask_card_number( '6037991122334455' ), 'Card masking for logs (NFR-02)' );
assert_throws( fn() => VarizYar_Currency::to_toman( 100, 'USD' ), InvalidArgumentException::class, 'Unsupported currency rejected' );
assert_throws( fn() => VarizYar_Currency::to_toman( 0, 'IRT' ), InvalidArgumentException::class, 'Zero amount rejected' );

// ---------------------------------------------------------------------------
// 2. FR-19 / FR-29 HMAC-SHA256 Verification Tests (Fail-closed)
// ---------------------------------------------------------------------------
$secret   = 'whsec_test_secret_varizyar_2026';
$raw_body = '{"amount":500137,"base_amount":500000,"confirmed_at":"2026-12-31T10:30:00+00:00","event":"payment.confirmed","order_ref":"1042","payment_id":"pay-uuid-1042"}';
$valid_sig = hash_hmac( 'sha256', $raw_body, $secret );

assert_same( true, VarizYar_Signature::verify( $raw_body, $secret, $valid_sig ), 'Valid HMAC-SHA256 accepted' );
assert_same( true, VarizYar_Signature::verify( $raw_body, $secret, strtoupper( $valid_sig ) ), 'Uppercase hex HMAC accepted' );
assert_same( false, VarizYar_Signature::verify( $raw_body . ' ', $secret, $valid_sig ), 'Tampered body rejected' );
assert_same( false, VarizYar_Signature::verify( $raw_body, 'wrong_secret', $valid_sig ), 'Wrong secret rejected' );
assert_same( false, VarizYar_Signature::verify( $raw_body, '', $valid_sig ), 'Empty secret fails closed' );
assert_same( false, VarizYar_Signature::verify( $raw_body, $secret, '' ), 'Empty signature fails closed' );

// ---------------------------------------------------------------------------
// 3. FR-29 Webhook Processor & Idempotency Tests
// ---------------------------------------------------------------------------
$order = new Mock_WC_Order(
	1042,
	array(
		'_varizyar_payment_id'    => 'pay-uuid-1042',
		'_varizyar_unique_amount' => 500137,
	)
);
$loader = static fn( string $order_ref, string $pid ) => ( '1042' === $order_ref ) ? $order : null;

// 3a. Invalid signature -> 401, order stays pending
$res_bad_sig = VarizYar_Webhook_Processor::process( $raw_body, 'bad_signature', $secret, $loader );
assert_same( 401, $res_bad_sig['http_code'], 'Invalid webhook signature returns 401' );
assert_same( 'pending', $order->status, 'Order stays pending on invalid signature' );

// 3b. Empty configured secret -> 401 fail-closed
$res_no_secret = VarizYar_Webhook_Processor::process( $raw_body, $valid_sig, '', $loader );
assert_same( 401, $res_no_secret['http_code'], 'Empty configured webhook secret fails closed with 401' );

// 3c. Amount mismatch -> 409 conflict
$tampered_amt_body = '{"amount":999999,"base_amount":500000,"confirmed_at":"2026-12-31T10:30:00+00:00","event":"payment.confirmed","order_ref":"1042","payment_id":"pay-uuid-1042"}';
$tampered_amt_sig  = hash_hmac( 'sha256', $tampered_amt_body, $secret );
$res_amt_mismatch  = VarizYar_Webhook_Processor::process( $tampered_amt_body, $tampered_amt_sig, $secret, $loader );
assert_same( 409, $res_amt_mismatch['http_code'], 'Mismatched unique amount returns 409' );
assert_same( 'pending', $order->status, 'Order stays pending on amount mismatch' );

// 3d. Valid webhook -> transitions order to Processing + records Persian note
$res_ok = VarizYar_Webhook_Processor::process( $raw_body, $valid_sig, $secret, $loader );
assert_same( 200, $res_ok['http_code'], 'Valid webhook returns 200' );
assert_same( 'ok', $res_ok['body']['status'], 'Valid webhook body status=ok' );
assert_same( 'processing', $order->status, 'Order transitions to processing (FR-29)' );
assert_same( 'pay-uuid-1042', $order->transaction_id, 'Order transaction_id set to payment_id' );
assert_same( 1, count( $order->notes ), 'Exactly 1 Persian order note recorded' );
assert_same( true, str_contains( $order->notes[0], '۵۰۰٬۱۳۷' ), 'Order note includes Persian formatted Toman amount' );

// 3e. Duplicate webhook (FR-29 idempotency) -> 200 already_processed, zero extra notes!
$res_dup = VarizYar_Webhook_Processor::process( $raw_body, $valid_sig, $secret, $loader );
assert_same( 200, $res_dup['http_code'], 'Duplicate webhook returns 200' );
assert_same( 'already_processed', $res_dup['body']['status'], 'Duplicate webhook returns already_processed' );
assert_same( 1, count( $order->notes ), 'Duplicate webhook adds ZERO extra order notes' );

// 3f. Replay timestamp protection (stale > 300s rejected with 401, fresh accepted)
$order2 = new Mock_WC_Order(
	1043,
	array(
		'_varizyar_payment_id'    => 'pay-uuid-1043',
		'_varizyar_unique_amount' => 250123,
	)
);
$body2   = '{"amount":250123,"base_amount":250000,"confirmed_at":"2026-12-31T10:30:00+00:00","event":"payment.confirmed","order_ref":"1043","payment_id":"pay-uuid-1043"}';
$sig2    = hash_hmac( 'sha256', $body2, $secret );
$loader2 = static fn( string $order_ref, string $pid ) => ( '1043' === $order_ref ) ? $order2 : null;

$now_ts = 1798713000;
$res_stale = VarizYar_Webhook_Processor::process( $body2, $sig2, $secret, $loader2, (string) ( $now_ts - 600 ), $now_ts );
assert_same( 401, $res_stale['http_code'], 'Stale webhook timestamp (>5m) rejected with 401' );
assert_same( 'pending', $order2->status, 'Order stays pending on replayed stale webhook' );

$res_bad_ts = VarizYar_Webhook_Processor::process( $body2, $sig2, $secret, $loader2, 'not-a-number', $now_ts );
assert_same( 401, $res_bad_ts['http_code'], 'Non-numeric webhook timestamp rejected with 401' );

$res_fresh = VarizYar_Webhook_Processor::process( $body2, $sig2, $secret, $loader2, (string) ( $now_ts - 10 ), $now_ts );
assert_same( 200, $res_fresh['http_code'], 'Fresh webhook timestamp accepted with 200' );
assert_same( 'processing', $order2->status, 'Order transitions to processing on fresh timestamp' );

// 3g. Renewed order + late SMS for earlier expired payment (FR-15 + FR-32)
$order3 = new Mock_WC_Order(
	1044,
	array(
		'_varizyar_payment_id'     => 'pay-uuid-1044-v2',
		'_varizyar_unique_amount'  => 300222,
		'_varizyar_known_payments' => json_encode(
			array(
				'pay-uuid-1044-v1' => 300111,
				'pay-uuid-1044-v2' => 300222,
			)
		),
	)
);
$loader3 = static fn( string $order_ref, string $pid ) => ( '1044' === $order_ref ) ? $order3 : null;

// Wrong amount for v1 still rejected with 409
$body3_bad = '{"amount":300222,"base_amount":300000,"confirmed_at":"2026-12-31T10:30:00+00:00","event":"payment.confirmed","order_ref":"1044","payment_id":"pay-uuid-1044-v1"}';
$res3_bad  = VarizYar_Webhook_Processor::process( $body3_bad, hash_hmac( 'sha256', $body3_bad, $secret ), $secret, $loader3 );
assert_same( 409, $res3_bad['http_code'], 'Renewed order rejects v1 payment_id with v2 amount (409)' );

// Unknown payment_id rejected with 409
$body3_unk = '{"amount":300111,"base_amount":300000,"confirmed_at":"2026-12-31T10:30:00+00:00","event":"payment.confirmed","order_ref":"1044","payment_id":"pay-uuid-1044-evil"}';
$res3_unk  = VarizYar_Webhook_Processor::process( $body3_unk, hash_hmac( 'sha256', $body3_unk, $secret ), $secret, $loader3 );
assert_same( 409, $res3_unk['http_code'], 'Renewed order rejects unknown payment_id (409)' );

// Late SMS confirming original v1 payment accepted with 200 -> Processing
$body3_ok = '{"amount":300111,"base_amount":300000,"confirmed_at":"2026-12-31T10:30:00+00:00","event":"payment.confirmed","order_ref":"1044","payment_id":"pay-uuid-1044-v1"}';
$res3_ok  = VarizYar_Webhook_Processor::process( $body3_ok, hash_hmac( 'sha256', $body3_ok, $secret ), $secret, $loader3 );
assert_same( 200, $res3_ok['http_code'], 'Renewed order accepts late-SMS webhook for prior v1 payment (200)' );
assert_same( 'processing', $order3->status, 'Renewed order transitions to processing on late v1 confirmation' );
assert_same( 'pay-uuid-1044-v1', $order3->transaction_id, 'Order transaction_id records confirmed v1 payment_id' );

// ---------------------------------------------------------------------------
// 4. FR-28 & woocommerce-plugin-dev Static Security & HPOS Checks
// ---------------------------------------------------------------------------
$payment_js = (string) file_get_contents( __DIR__ . '/../assets/js/varizyar-payment.js' );
$blocks_js  = (string) file_get_contents( __DIR__ . '/../assets/js/varizyar-blocks.js' );
assert_same( false, stripos( $payment_js, 'api_key' ) !== false, 'varizyar-payment.js never references api_key (FR-28)' );
assert_same( false, stripos( $payment_js, 'webhook_secret' ) !== false, 'varizyar-payment.js never references webhook_secret' );
assert_same( false, stripos( $blocks_js, 'api_key' ) !== false, 'varizyar-blocks.js never references api_key (FR-28)' );
assert_same( true, str_contains( $payment_js, 'nonce' ), 'varizyar-payment.js sends WP nonce on status polling' );

$gateway_php = (string) file_get_contents( __DIR__ . '/../includes/class-varizyar-gateway.php' );
assert_same( true, str_contains( $gateway_php, 'wp_verify_nonce' ), 'Gateway verifies WP nonce on renew and polling' );
assert_same( true, str_contains( $gateway_php, 'wp_nonce_url' ), 'Gateway signs renew link with wp_nonce_url' );
assert_same( true, str_contains( $gateway_php, 'can_view_order_payment' ), 'Gateway enforces order ownership/key check before rendering PAN' );
assert_same( false, str_contains( $gateway_php, 'get_post_meta(' ), 'HPOS compliance: zero get_post_meta calls' );
assert_same( false, str_contains( $gateway_php, 'update_post_meta(' ), 'HPOS compliance: zero update_post_meta calls' );
assert_same( true, file_exists( __DIR__ . '/../uninstall.php' ), 'uninstall.php exists for clean cleanup' );
assert_same( true, file_exists( __DIR__ . '/../index.php' ), 'Root index.php directory guard exists' );
assert_same( true, file_exists( __DIR__ . '/../includes/index.php' ), 'includes/index.php directory guard exists' );

echo "\n=== VarizYar WooCommerce Plugin Tests: {$passed} passed, {$failed} failed ===\n";
exit( $failed > 0 ? 1 : 0 );
