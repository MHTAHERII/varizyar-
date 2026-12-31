<?php
/**
 * Pure, testable webhook processor for VarizYar payment confirmations (FR-29, NFR-02, NFR-04).
 *
 * @package VarizYar_WooCommerce
 * @since   1.0.0
 */

defined( 'ABSPATH' ) || defined( 'VARIZYAR_TESTING' ) || exit;

final class VarizYar_Webhook_Processor {

	/**
	 * Maximum allowed age/skew for X-VarizYar-Timestamp replay protection (seconds).
	 */
	public const MAX_TIMESTAMP_SKEW_SECONDS = 300;

	/**
	 * Validate HMAC-SHA256 signature on raw body, check optional timestamp freshness,
	 * and idempotently confirm the matching WooCommerce order.
	 *
	 * @since 1.0.0
	 *
	 * @param string      $raw_body         Raw HTTP request body bytes.
	 * @param string      $signature        Value of X-VarizYar-Signature header.
	 * @param string      $webhook_secret   Store's configured webhook secret.
	 * @param callable    $order_loader     Callback(string $order_ref, string $payment_id): object|null.
	 * @param string|null $timestamp_header Optional X-VarizYar-Timestamp header (Unix seconds).
	 * @param int|null    $now_ts           Optional reference Unix timestamp for testing.
	 * @return array{http_code:int, body:array<string,mixed>}
	 */
	public static function process(
		string $raw_body,
		string $signature,
		string $webhook_secret,
		callable $order_loader,
		?string $timestamp_header = null,
		?int $now_ts = null
	): array {
		// 1. Fail-closed timing-safe HMAC-SHA256 verification on exact raw body (FR-19, FR-29, NFR-02).
		if ( ! VarizYar_Signature::verify( $raw_body, $webhook_secret, $signature ) ) {
			return array(
				'http_code' => 401,
				'body'      => array(
					'status'  => 'error',
					'message' => 'امضای وبهوک نامعتبر است.',
				),
			);
		}

		// 2. Replay protection on X-VarizYar-Timestamp when provided.
		if ( null !== $timestamp_header && '' !== trim( $timestamp_header ) ) {
			$clean_ts = trim( $timestamp_header );
			if ( ! ctype_digit( $clean_ts ) ) {
				return array(
					'http_code' => 401,
					'body'      => array(
						'status'  => 'error',
						'message' => 'برچسب زمانی وبهوک نامعتبر است.',
					),
				);
			}
			$current_ts = $now_ts ?? time();
			if ( abs( $current_ts - (int) $clean_ts ) > self::MAX_TIMESTAMP_SKEW_SECONDS ) {
				return array(
					'http_code' => 401,
					'body'      => array(
						'status'  => 'error',
						'message' => 'زمان ارسال وبهوک منقضی شده است.',
					),
				);
			}
		}

		// 3. Decode JSON payload.
		$payload = json_decode( $raw_body, true );
		if ( ! is_array( $payload ) ) {
			return array(
				'http_code' => 400,
				'body'      => array(
					'status'  => 'error',
					'message' => 'بدنه JSON وبهوک نامعتبر است.',
				),
			);
		}

		$event        = isset( $payload['event'] ) ? (string) $payload['event'] : '';
		$payment_id   = isset( $payload['payment_id'] ) ? trim( (string) $payload['payment_id'] ) : '';
		$order_ref    = isset( $payload['order_ref'] ) ? trim( (string) $payload['order_ref'] ) : '';
		$amount       = isset( $payload['amount'] ) ? (int) $payload['amount'] : 0;
		$confirmed_at = isset( $payload['confirmed_at'] ) ? trim( (string) $payload['confirmed_at'] ) : '';

		if ( 'payment.confirmed' !== $event || '' === $payment_id || '' === $order_ref || $amount <= 0 ) {
			return array(
				'http_code' => 400,
				'body'      => array(
					'status'  => 'error',
					'message' => 'فیلدهای الزامی وبهوک ناقص است.',
				),
			);
		}

		// 4. Load WooCommerce order.
		$order = $order_loader( $order_ref, $payment_id );
		if ( ! is_object( $order ) ) {
			return array(
				'http_code' => 404,
				'body'      => array(
					'status'  => 'error',
					'message' => 'سفارش متناظر یافت نشد.',
				),
			);
		}

		// 5. Verify payment_id & unique_amount match the order metadata (including prior renewed payments for FR-15).
		$stored_payment_id = (string) $order->get_meta( '_varizyar_payment_id', true );
		$stored_unique     = (int) $order->get_meta( '_varizyar_unique_amount', true );
		$known_raw         = (string) $order->get_meta( '_varizyar_known_payments', true );
		$known_map         = '' !== $known_raw ? json_decode( $known_raw, true ) : array();
		if ( ! is_array( $known_map ) ) {
			$known_map = array();
		}
		if ( '' !== $stored_payment_id && ! isset( $known_map[ $stored_payment_id ] ) ) {
			$known_map[ $stored_payment_id ] = $stored_unique;
		}

		if ( ! empty( $known_map ) ) {
			$matched_expected_amount = null;
			foreach ( $known_map as $known_pid => $known_amt ) {
				if ( is_string( $known_pid ) && hash_equals( $known_pid, $payment_id ) ) {
					$matched_expected_amount = (int) $known_amt;
					break;
				}
			}

			if ( null === $matched_expected_amount ) {
				return array(
					'http_code' => 409,
					'body'      => array(
						'status'  => 'error',
						'message' => 'شناسه پرداخت با سفارش مطابقت ندارد.',
					),
				);
			}

			if ( $matched_expected_amount > 0 && $matched_expected_amount !== $amount ) {
				return array(
					'http_code' => 409,
					'body'      => array(
						'status'  => 'error',
						'message' => 'مبلغ تاییدشده با مبلغ یکتای سفارش مطابقت ندارد.',
					),
				);
			}
		} elseif ( $stored_unique > 0 && $stored_unique !== $amount ) {
			return array(
				'http_code' => 409,
				'body'      => array(
					'status'  => 'error',
					'message' => 'مبلغ تاییدشده با مبلغ یکتای سفارش مطابقت ندارد.',
				),
			);
		}

		// 6. Idempotency check (FR-29, NFR-04): duplicate webhooks have zero side-effects.
		$already_processed = ( 'yes' === (string) $order->get_meta( '_varizyar_webhook_processed', true ) );
		if ( $already_processed || $order->has_status( array( 'processing', 'completed' ) ) ) {
			return array(
				'http_code' => 200,
				'body'      => array(
					'status'     => 'already_processed',
					'order_id'   => $order->get_id(),
					'payment_id' => $payment_id,
				),
			);
		}

		// 7. Transition order to Processing and record audit note (FR-29, HPOS CRUD).
		$order->update_meta_data( '_varizyar_webhook_processed', 'yes' );
		$order->update_meta_data( '_varizyar_payment_id', $payment_id );
		$order->update_meta_data( '_varizyar_confirmed_amount', (string) $amount );
		$order->update_meta_data( '_varizyar_confirmed_at', $confirmed_at );
		if ( method_exists( $order, 'set_transaction_id' ) ) {
			$order->set_transaction_id( $payment_id );
		}
		$order->save();

		$formatted_toman = VarizYar_Currency::format_persian_number( $amount );
		$note            = sprintf(
			'پرداخت کارت‌به‌کارت توسط واریزیار به صورت خودکار تأیید شد. مبلغ واریزی: %s تومان | شناسه پرداخت: %s',
			$formatted_toman,
			$payment_id
		);

		$order->update_status( 'processing', $note );

		if ( function_exists( 'wc_reduce_stock_levels' ) ) {
			wc_reduce_stock_levels( $order->get_id() );
		}

		return array(
			'http_code' => 200,
			'body'      => array(
				'status'       => 'ok',
				'order_id'     => $order->get_id(),
				'order_status' => 'processing',
				'payment_id'   => $payment_id,
			),
		);
	}
}
