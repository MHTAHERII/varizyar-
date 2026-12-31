<?php
/**
 * Pure, testable webhook processor for VarizYar payment confirmations (FR-29, NFR-02, NFR-04).
 */

defined( 'ABSPATH' ) || defined( 'VARIZYAR_TESTING' ) || exit;

final class VarizYar_Webhook_Processor {

	/**
	 * Validate HMAC-SHA256 signature and idempotently confirm the matching WooCommerce order.
	 *
	 * @param string   $raw_body       Raw HTTP request body bytes.
	 * @param string   $signature      Value of X-VarizYar-Signature header.
	 * @param string   $webhook_secret Store's configured webhook secret.
	 * @param callable $order_loader   Callback(string $order_ref, string $payment_id): object|null.
	 * @return array{http_code:int, body:array<string,mixed>}
	 */
	public static function process(
		string $raw_body,
		string $signature,
		string $webhook_secret,
		callable $order_loader
	): array {
		// 1. Fail-closed HMAC-SHA256 verification (FR-19, FR-29, NFR-02).
		if ( ! VarizYar_Signature::verify( $raw_body, $webhook_secret, $signature ) ) {
			return array(
				'http_code' => 401,
				'body'      => array(
					'status'  => 'error',
					'message' => 'امضای وبهوک نامعتبر است.',
				),
			);
		}

		// 2. Decode JSON payload.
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

		// 3. Load WooCommerce order.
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

		// 4. Verify payment_id & unique_amount match the order metadata to prevent spoofing.
		$stored_payment_id = (string) $order->get_meta( '_varizyar_payment_id', true );
		$stored_unique     = (int) $order->get_meta( '_varizyar_unique_amount', true );

		if ( '' !== $stored_payment_id && ! hash_equals( $stored_payment_id, $payment_id ) ) {
			return array(
				'http_code' => 409,
				'body'      => array(
					'status'  => 'error',
					'message' => 'شناسه پرداخت با سفارش مطابقت ندارد.',
				),
			);
		}

		if ( $stored_unique > 0 && $stored_unique !== $amount ) {
			return array(
				'http_code' => 409,
				'body'      => array(
					'status'  => 'error',
					'message' => 'مبلغ تاییدشده با مبلغ یکتای سفارش مطابقت ندارد.',
				),
			);
		}

		// 5. Idempotency check (FR-29, NFR-04): duplicate webhooks have zero side-effects.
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

		// 6. Transition order to Processing and record audit note (FR-29).
		$order->update_meta_data( '_varizyar_webhook_processed', 'yes' );
		$order->update_meta_data( '_varizyar_payment_id', $payment_id );
		$order->update_meta_data( '_varizyar_confirmed_amount', $amount );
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
