<?php
/**
 * Server-side HTTP client for VarizYar REST API (FR-04, FR-21, FR-28).
 *
 * API Key is used ONLY on the WordPress server and NEVER exposed to customer browsers.
 */

defined( 'ABSPATH' ) || defined( 'VARIZYAR_TESTING' ) || exit;

final class VarizYar_API_Client {

	private string $base_url;
	private string $api_key;
	private int $timeout;

	public function __construct( string $base_url, string $api_key, int $timeout = 12 ) {
		$this->base_url = rtrim( trim( $base_url ), '/' );
		$this->api_key  = trim( $api_key );
		$this->timeout  = $timeout;
	}

	/**
	 * Create (or idempotently retrieve) a VarizYar unique-amount payment (FR-04, FR-32).
	 *
	 * @param int    $amount_toman Positive integer Toman amount.
	 * @param string $order_ref    WooCommerce order reference.
	 * @return array<string,mixed>|WP_Error
	 */
	public function create_payment( int $amount_toman, string $order_ref ) {
		if ( '' === $this->base_url || '' === $this->api_key ) {
			return new WP_Error(
				'varizyar_not_configured',
				'تنظیمات درگاه واریزیار (آدرس سرور یا کلید API) تکمیل نشده است.'
			);
		}

		$url      = $this->base_url . '/api/v1/payments';
		$response = wp_remote_post(
			$url,
			array(
				'timeout'   => $this->timeout,
				'sslverify' => true,
				'headers'   => array(
					'Content-Type' => 'application/json; charset=utf-8',
					'Accept'       => 'application/json',
					'X-API-Key'    => $this->api_key,
				),
				'body'    => wp_json_encode(
					array(
						'amount'    => $amount_toman,
						'order_ref' => $order_ref,
					)
				),
			)
		);

		return $this->parse_response( $response );
	}

	/**
	 * Query payment status from VarizYar using store API key (FR-21).
	 *
	 * @param string $payment_id VarizYar payment UUID.
	 * @return array<string,mixed>|WP_Error
	 */
	public function get_payment( string $payment_id ) {
		if ( '' === $this->base_url || '' === $this->api_key ) {
			return new WP_Error(
				'varizyar_not_configured',
				'تنظیمات درگاه واریزیار تکمیل نشده است.'
			);
		}

		$url      = $this->base_url . '/api/v1/payments/' . rawurlencode( $payment_id );
		$response = wp_remote_get(
			$url,
			array(
				'timeout'   => $this->timeout,
				'sslverify' => true,
				'headers'   => array(
					'Accept'    => 'application/json',
					'X-API-Key' => $this->api_key,
				),
			)
		);

		return $this->parse_response( $response );
	}

	/**
	 * Parse WP HTTP response into associative array or WP_Error.
	 *
	 * @param array<string,mixed>|WP_Error $response WP HTTP API response.
	 * @return array<string,mixed>|WP_Error
	 */
	private function parse_response( $response ) {
		if ( is_wp_error( $response ) ) {
			return new WP_Error(
				'varizyar_connection_error',
				'اتصال به سرور واریزیار برقرار نشد: ' . $response->get_error_message()
			);
		}

		$code = (int) wp_remote_retrieve_response_code( $response );
		$body = (string) wp_remote_retrieve_body( $response );
		$data = json_decode( $body, true );

		if ( $code >= 200 && $code < 300 && is_array( $data ) ) {
			return $data;
		}

		$detail = 'خطا در ارتباط با سرور واریزیار.';
		if ( is_array( $data ) && isset( $data['detail'] ) && is_string( $data['detail'] ) ) {
			$detail = $data['detail'];
		}

		return new WP_Error(
			'varizyar_api_error',
			$detail,
			array( 'status' => $code )
		);
	}
}
