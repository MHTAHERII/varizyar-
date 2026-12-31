<?php
/**
 * VarizYar WooCommerce Payment Gateway (FR-26..30, FR-35).
 */

defined( 'ABSPATH' ) || exit;

require_once VARIZYAR_WC_PLUGIN_DIR . 'includes/class-varizyar-webhook-processor.php';

class VarizYar_WC_Gateway extends WC_Payment_Gateway {

	private string $api_url = '';
	private string $api_key = '';
	private string $webhook_secret = '';

	public function __construct() {
		$this->id                 = 'varizyar';
		$this->icon               = '';
		$this->has_fields         = false;
		$this->method_title       = 'کارت‌به‌کارت خودکار (واریزیار)';
		$this->method_description = 'تأیید خودکار پرداخت کارت‌به‌کارت بدون نیاز به ارسال رسید از طریق سرویس واریزیار.';
		$this->supports           = array( 'products' );

		$this->init_form_fields();
		$this->init_settings();

		$this->enabled        = (string) $this->get_option( 'enabled', 'no' );
		$this->title          = (string) $this->get_option( 'title', 'کارت‌به‌کارت خودکار (واریزیار)' );
		$this->description    = (string) $this->get_option(
			'description',
			'مبلغ یکتای سفارش را به شماره کارت نمایش‌داده‌شده واریز کنید؛ سفارش شما ظرف چند ثانیه به صورت خودکار تأیید می‌شود.'
		);
		$this->api_url        = rtrim( (string) $this->get_option( 'api_url', 'http://backend:8000' ), '/' );
		$this->api_key        = (string) $this->get_option( 'api_key', '' );
		$this->webhook_secret = (string) $this->get_option( 'webhook_secret', '' );

		// Admin settings save hook.
		add_action( 'woocommerce_update_options_payment_gateways_' . $this->id, array( $this, 'process_admin_options' ) );

		// Customer payment instructions on order-pay & thankyou pages (FR-27).
		add_action( 'woocommerce_receipt_' . $this->id, array( $this, 'render_receipt_page' ) );
		add_action( 'woocommerce_thankyou_' . $this->id, array( $this, 'render_thankyou_page' ) );

		// WooCommerce API endpoints:
		// 1. Signed webhook receiver: /?wc-api=varizyar (FR-29)
		// 2. Secure server-side polling endpoint: /?wc-api=varizyar_status (FR-28)
		add_action( 'woocommerce_api_varizyar', array( $this, 'handle_webhook' ) );
		add_action( 'woocommerce_api_varizyar_status', array( $this, 'handle_status_poll' ) );
	}

	/**
	 * Gateway admin settings fields (FR-30).
	 */
	public function init_form_fields(): void {
		$webhook_endpoint = function_exists( 'WC' ) && WC()
			? WC()->api_request_url( 'varizyar' )
			: home_url( '/?wc-api=varizyar' );

		$this->form_fields = array(
			'enabled'        => array(
				'title'   => 'فعال / غیرفعال',
				'type'    => 'checkbox',
				'label'   => 'فعال‌سازی روش پرداخت کارت‌به‌کارت خودکار (واریزیار)',
				'default' => 'yes',
			),
			'title'          => array(
				'title'       => 'عنوان در صفحه تسویه',
				'type'        => 'text',
				'description' => 'عنوانی که مشتری هنگام انتخاب روش پرداخت مشاهده می‌کند.',
				'default'     => 'کارت‌به‌کارت خودکار (واریزیار)',
				'desc_tip'    => true,
			),
			'description'    => array(
				'title'       => 'توضیح در صفحه تسویه',
				'type'        => 'textarea',
				'description' => 'توضیح کوتاه برای راهنمایی مشتری زیر نام درگاه.',
				'default'     => 'بدون نیاز به ارسال رسید! مبلغ یکتای سفارش را کارت‌به‌کارت کنید تا سفارش شما بلافاصله خودکار تأیید شود.',
				'desc_tip'    => true,
			),
			'api_url'        => array(
				'title'       => 'آدرس سرور واریزیار',
				'type'        => 'text',
				'description' => 'آدرس پایه API واریزیار بدون اسلش انتهایی (مثال: https://api.varizyar.ir یا در Docker: http://backend:8000).',
				'default'     => 'http://backend:8000',
				'placeholder' => 'https://api.varizyar.ir',
			),
			'api_key'        => array(
				'title'       => 'کلید API فروشگاه',
				'type'        => 'password',
				'description' => 'کلید vy_live_... تولیدشده در داشبورد واریزیار. این کلید فقط در سرور ذخیره می‌شود و هرگز به مرورگر مشتری فرستاده نمی‌شود.',
				'default'     => '',
			),
			'webhook_secret' => array(
				'title'       => 'راز امضای وبهوک (Webhook Secret)',
				'type'        => 'password',
				'description' => sprintf(
					'راز whsec_... برای بررسی امضای HMAC-SHA256 وبهوک‌ها. آدرس وبهوک این فروشگاه جهت ثبت در داشبورد واریزیار: <code>%s</code>',
					esc_html( $webhook_endpoint )
				),
				'default'     => '',
			),
		);
	}

	/**
	 * Check gateway availability on checkout.
	 */
	public function is_available(): bool {
		if ( ! parent::is_available() ) {
			return false;
		}
		return '' !== trim( $this->api_url ) && '' !== trim( $this->api_key );
	}

	/**
	 * Create a VarizYar unique-amount payment and redirect customer to order-pay page (FR-04, FR-26, FR-35).
	 *
	 * @param int $order_id WooCommerce order ID.
	 * @return array<string,string>
	 */
	public function process_payment( $order_id ): array {
		$order = wc_get_order( $order_id );
		if ( ! $order ) {
			wc_add_notice( 'سفارش یافت نشد. لطفاً دوباره تلاش کنید.', 'error' );
			return array( 'result' => 'failure' );
		}

		$result = $this->ensure_varizyar_payment( $order );
		if ( is_wp_error( $result ) ) {
			wc_add_notice( $result->get_error_message(), 'error' );
			return array( 'result' => 'failure' );
		}

		if ( WC()->cart ) {
			WC()->cart->empty_cart();
		}

		return array(
			'result'   => 'success',
			'redirect' => $order->get_checkout_payment_url( true ),
		);
	}

	/**
	 * Ensure a valid active VarizYar payment exists on this order (handles FR-32 & expired retries).
	 *
	 * @param WC_Order $order WooCommerce order.
	 * @return array<string,mixed>|WP_Error
	 */
	private function ensure_varizyar_payment( WC_Order $order ) {
		try {
			$amount_toman = VarizYar_Currency::to_toman( $order->get_total(), $order->get_currency() );
		} catch ( InvalidArgumentException $exc ) {
			return new WP_Error( 'varizyar_currency_error', $exc->getMessage() );
		}

		$client   = new VarizYar_API_Client( $this->api_url, $this->api_key );
		$response = $client->create_payment( $amount_toman, (string) $order->get_id() );

		if ( is_wp_error( $response ) ) {
			$this->log( sprintf( 'Payment creation failed for order #%d: %s', $order->get_id(), $response->get_error_message() ), 'error' );
			return $response;
		}

		$order->update_meta_data( '_varizyar_payment_id', sanitize_text_field( (string) ( $response['id'] ?? '' ) ) );
		$order->update_meta_data( '_varizyar_base_amount', (int) ( $response['base_amount'] ?? $amount_toman ) );
		$order->update_meta_data( '_varizyar_unique_amount', (int) ( $response['unique_amount'] ?? 0 ) );
		$order->update_meta_data( '_varizyar_unique_amount_rial', (int) ( $response['unique_amount_rial'] ?? 0 ) );
		$order->update_meta_data( '_varizyar_card_number', sanitize_text_field( (string) ( $response['card_number'] ?? '' ) ) );
		$order->update_meta_data( '_varizyar_holder_name', sanitize_text_field( (string) ( $response['holder_name'] ?? '' ) ) );
		$order->update_meta_data( '_varizyar_bank', sanitize_text_field( (string) ( $response['bank'] ?? '' ) ) );
		$order->update_meta_data( '_varizyar_expires_at', sanitize_text_field( (string) ( $response['expires_at'] ?? '' ) ) );
		$order->save();

		// NFR-02: Never log full card PAN!
		$this->log(
			sprintf(
				'Created VarizYar payment %s for order #%d (unique=%d Toman, card=%s)',
				(string) ( $response['id'] ?? '' ),
				$order->get_id(),
				(int) ( $response['unique_amount'] ?? 0 ),
				VarizYar_Currency::mask_card_number( (string) ( $response['card_number'] ?? '' ) )
			)
		);

		return $response;
	}

	/**
	 * Render payment screen on order-pay page (FR-27, FR-28).
	 *
	 * @param int|string $order_id WooCommerce order ID.
	 */
	public function render_receipt_page( $order_id ): void {
		$order = wc_get_order( absint( $order_id ) );
		if ( ! $order ) {
			return;
		}
		if ( $order->has_status( array( 'processing', 'completed' ) ) ) {
			$this->render_confirmed_banner( $order );
			return;
		}
		$this->render_payment_box( $order );
	}

	/**
	 * Render payment box or confirmed banner on thankyou page.
	 *
	 * @param int|string $order_id WooCommerce order ID.
	 */
	public function render_thankyou_page( $order_id ): void {
		$order = wc_get_order( absint( $order_id ) );
		if ( ! $order ) {
			return;
		}

		if ( $order->has_status( array( 'processing', 'completed' ) ) ) {
			$this->render_confirmed_banner( $order );
			return;
		}

		$this->render_payment_box( $order );
	}

	/**
	 * Render confirmed payment status notice for paid orders.
	 */
	private function render_confirmed_banner( WC_Order $order ): void {
		wp_enqueue_style(
			'varizyar-checkout',
			VARIZYAR_WC_PLUGIN_URL . 'assets/css/varizyar-checkout.css',
			array(),
			VARIZYAR_WC_VERSION
		);
		$unique_amount = (int) $order->get_meta( '_varizyar_unique_amount', true );
		echo '<div class="varizyar-box varizyar-box--confirmed" dir="rtl">';
		echo '<div class="varizyar-status-pill varizyar-status-pill--ok">پرداخت کارت‌به‌کارت تأیید شد</div>';
		echo '<p class="varizyar-confirmed-text">';
		echo esc_html(
			sprintf(
				'واریز مبلغ %s تومان به صورت خودکار توسط واریزیار تأیید و سفارش شما در حال پردازش است.',
				VarizYar_Currency::format_persian_number( $unique_amount )
			)
		);
		echo '</p></div>';
	}

	/**
	 * Render the Persian RTL card-to-card payment instructions with copy & countdown (FR-27, FR-28).
	 */
	private function render_payment_box( WC_Order $order ): void {
		// If payment expired and user clicked refresh, generate a fresh unique amount per FR-32.
		$payment_id = (string) $order->get_meta( '_varizyar_payment_id', true );
		$expires_at = (string) $order->get_meta( '_varizyar_expires_at', true );
		$is_expired = '' !== $expires_at && strtotime( $expires_at ) !== false && strtotime( $expires_at ) <= time();

		if ( '' === $payment_id || ( $is_expired && isset( $_GET['varizyar_renew'] ) ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			$created = $this->ensure_varizyar_payment( $order );
			if ( is_wp_error( $created ) ) {
				echo '<div class="woocommerce-error" dir="rtl">' . esc_html( $created->get_error_message() ) . '</div>';
				return;
			}
		}

		$base_amount   = (int) $order->get_meta( '_varizyar_base_amount', true );
		$unique_amount = (int) $order->get_meta( '_varizyar_unique_amount', true );
		$unique_rial   = (int) $order->get_meta( '_varizyar_unique_amount_rial', true );
		if ( $unique_rial <= 0 && $unique_amount > 0 ) {
			$unique_rial = VarizYar_Currency::toman_to_rial( $unique_amount );
		}
		$card_number = (string) $order->get_meta( '_varizyar_card_number', true );
		$holder_name = (string) $order->get_meta( '_varizyar_holder_name', true );
		$bank_name   = (string) $order->get_meta( '_varizyar_bank', true );
		$expires_at  = (string) $order->get_meta( '_varizyar_expires_at', true );
		$delta       = max( 0, $unique_amount - $base_amount );

		wp_enqueue_style(
			'varizyar-checkout',
			VARIZYAR_WC_PLUGIN_URL . 'assets/css/varizyar-checkout.css',
			array(),
			VARIZYAR_WC_VERSION
		);

		wp_enqueue_script(
			'varizyar-payment',
			VARIZYAR_WC_PLUGIN_URL . 'assets/js/varizyar-payment.js',
			array(),
			VARIZYAR_WC_VERSION,
			true
		);

		// FR-28: NEVER expose api_key or webhook_secret to customer browser — ONLY order_id + WooCommerce order_key!
		wp_localize_script(
			'varizyar-payment',
			'VarizYarPaymentConfig',
			array(
				'pollUrl'      => WC()->api_request_url( 'varizyar_status' ),
				'orderId'      => $order->get_id(),
				'orderKey'     => $order->get_order_key(),
				'expiresAt'    => $expires_at,
				'returnUrl'    => $order->get_checkout_order_received_url(),
				'renewUrl'     => add_query_arg( 'varizyar_renew', '1', $order->get_checkout_payment_url( true ) ),
				'pollInterval' => 3000,
			)
		);

		$formatted_toman = VarizYar_Currency::format_persian_number( $unique_amount );
		$formatted_rial  = VarizYar_Currency::format_persian_number( $unique_rial );
		$formatted_delta = VarizYar_Currency::format_persian_number( $delta );
		$grouped_card    = VarizYar_Currency::format_card_number( $card_number );
		?>
		<div class="varizyar-box" id="varizyar-payment-box" dir="rtl">
			<div class="varizyar-header">
				<div>
					<h3 class="varizyar-title">پرداخت کارت‌به‌کارت خودکار (واریزیار)</h3>
					<p class="varizyar-subtitle">بدون نیاز به ارسال رسید — تأیید خودکار زیر ۵ ثانیه پس از واریز</p>
				</div>
				<div class="varizyar-timer-badge" aria-live="polite">
					<span class="varizyar-timer-label">مهلت واریز:</span>
					<strong id="varizyar-countdown" class="varizyar-timer-value" dir="ltr">--:--</strong>
				</div>
			</div>

			<div class="varizyar-alert" role="note">
				<strong>نکته مهم:</strong> لطفاً <u>دقیقاً</u> مبلغ یکتای زیر (شامل +<?php echo esc_html( $formatted_delta ); ?> تومان کد شناسایی سفارش) را واریز کنید تا سیستم سفارش شما را خودکار تأیید کند.
			</div>

			<div class="varizyar-grid">
				<div class="varizyar-field varizyar-field--highlight">
					<span class="varizyar-label">مبلغ دقیق قابل واریز (تومان)</span>
					<div class="varizyar-value-row">
						<span class="varizyar-amount-main"><?php echo esc_html( $formatted_toman ); ?> <small>تومان</small></span>
						<button type="button" class="varizyar-copy-btn" data-copy="<?php echo esc_attr( (string) $unique_amount ); ?>">کپی تومان</button>
					</div>
				</div>

				<div class="varizyar-field">
					<span class="varizyar-label">معادل به ریال (برای همراه بانک / آپ / کارتخوان)</span>
					<div class="varizyar-value-row">
						<span class="varizyar-amount-sub"><?php echo esc_html( $formatted_rial ); ?> <small>ریال</small></span>
						<button type="button" class="varizyar-copy-btn" data-copy="<?php echo esc_attr( (string) $unique_rial ); ?>">کپی ریال</button>
					</div>
				</div>

				<div class="varizyar-field varizyar-field--full">
					<span class="varizyar-label">شماره کارت مقصد (بانک <?php echo esc_html( $bank_name ); ?>)</span>
					<div class="varizyar-value-row">
						<span class="varizyar-card-number" dir="ltr"><?php echo esc_html( $grouped_card ); ?></span>
						<button type="button" class="varizyar-copy-btn" data-copy="<?php echo esc_attr( $card_number ); ?>">کپی شماره کارت</button>
					</div>
					<div class="varizyar-holder">
						به نام: <strong><?php echo esc_html( $holder_name ); ?></strong>
					</div>
				</div>
			</div>

			<div id="varizyar-status-banner" class="varizyar-status-banner varizyar-status-banner--pending" role="status" aria-live="polite">
				<span class="varizyar-spinner" aria-hidden="true"></span>
				<span id="varizyar-status-text">در انتظار دریافت پیامک واریز از بانک... این صفحه به صورت خودکار بروزرسانی می‌شود.</span>
			</div>

			<div id="varizyar-expired-actions" class="varizyar-expired-actions" hidden>
				<a href="<?php echo esc_url( add_query_arg( 'varizyar_renew', '1', $order->get_checkout_payment_url( true ) ) ); ?>" class="varizyar-renew-btn">
					دریافت مبلغ یکتای جدید برای این سفارش
				</a>
			</div>
		</div>
		<?php
	}

	/**
	 * Server-side status polling endpoint called by customer browser with order_id + order_key (FR-28).
	 */
	public function handle_status_poll(): void {
		nocache_headers();

		$order_id  = isset( $_GET['order_id'] ) ? absint( $_GET['order_id'] ) : 0; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		$order_key = isset( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended

		if ( $order_id <= 0 || '' === $order_key ) {
			wp_send_json_error( array( 'message' => 'پارامترهای سفارش نامعتبر است.' ), 400 );
		}

		$order = wc_get_order( $order_id );
		if ( ! $order || ! $order->key_is_valid( $order_key ) ) {
			wp_send_json_error( array( 'message' => 'دسترسی به این سفارش مجاز نیست.' ), 403 );
		}

		if ( $order->has_status( array( 'processing', 'completed' ) ) ) {
			wp_send_json_success(
				array(
					'status'       => 'confirmed',
					'order_status' => $order->get_status(),
					'redirect_url' => $order->get_checkout_order_received_url(),
				)
			);
		}

		$payment_id = (string) $order->get_meta( '_varizyar_payment_id', true );
		$expires_at = (string) $order->get_meta( '_varizyar_expires_at', true );
		$status     = 'pending';

		if ( '' !== $payment_id ) {
			$client = new VarizYar_API_Client( $this->api_url, $this->api_key, 6 );
			$remote = $client->get_payment( $payment_id );
			if ( ! is_wp_error( $remote ) && isset( $remote['status'] ) ) {
				$status = sanitize_text_field( (string) $remote['status'] );
			}
		}

		if ( 'pending' === $status && '' !== $expires_at && strtotime( $expires_at ) !== false && strtotime( $expires_at ) <= time() ) {
			$status = 'expired';
		}

		wp_send_json_success(
			array(
				'status'       => $status,
				'order_status' => $order->get_status(),
				'expires_at'   => $expires_at,
				'redirect_url' => $order->get_checkout_order_received_url(),
			)
		);
	}

	/**
	 * Receive and verify HMAC-SHA256 signed confirmation webhook from VarizYar (FR-29).
	 */
	public function handle_webhook(): void {
		nocache_headers();

		$raw_body  = (string) file_get_contents( 'php://input' );
		$signature = isset( $_SERVER['HTTP_X_VARIZYAR_SIGNATURE'] )
			? sanitize_text_field( wp_unslash( $_SERVER['HTTP_X_VARIZYAR_SIGNATURE'] ) )
			: '';

		$order_loader = static function ( string $order_ref, string $payment_id ) {
			$order_id = absint( $order_ref );
			if ( $order_id > 0 ) {
				$order = wc_get_order( $order_id );
				if ( $order ) {
					return $order;
				}
			}

			// Fallback lookup by VarizYar payment_id meta (HPOS-compatible wc_get_orders).
			$orders = wc_get_orders(
				array(
					'limit'      => 1,
					'meta_key'   => '_varizyar_payment_id',
					'meta_value' => $payment_id,
				)
			);
			return ! empty( $orders ) ? $orders[0] : null;
		};

		$result = VarizYar_Webhook_Processor::process(
			$raw_body,
			$signature,
			$this->webhook_secret,
			$order_loader
		);

		$this->log(
			sprintf(
				'Webhook processed: HTTP %d (%s)',
				$result['http_code'],
				wp_json_encode( $result['body'] )
			),
			$result['http_code'] >= 400 ? 'warning' : 'info'
		);

		status_header( $result['http_code'] );
		header( 'Content-Type: application/json; charset=utf-8' );
		echo wp_json_encode( $result['body'] );
		exit;
	}

	/**
	 * Write masked diagnostic logs via WooCommerce logger (NFR-02).
	 */
	private function log( string $message, string $level = 'info' ): void {
		if ( function_exists( 'wc_get_logger' ) ) {
			wc_get_logger()->log( $level, $message, array( 'source' => 'varizyar' ) );
		}
	}
}
