<?php
/**
 * VarizYar WooCommerce Payment Gateway (FR-26..30, FR-35, NFR-02).
 *
 * @package VarizYar_WooCommerce
 * @since   1.0.0
 */

defined( 'ABSPATH' ) || exit;

require_once VARIZYAR_WC_PLUGIN_DIR . 'includes/class-varizyar-webhook-processor.php';

class VarizYar_WC_Gateway extends WC_Payment_Gateway {

	private string $api_url = '';
	private string $api_key = '';
	private string $webhook_secret = '';

	/**
	 * Initialize gateway settings and hooks.
	 *
	 * @since 1.0.0
	 */
	public function __construct() {
		$this->id                 = 'varizyar';
		$this->icon               = '';
		$this->has_fields         = false;
		$this->method_title       = __( 'کارت‌به‌کارت خودکار (واریزیار)', 'varizyar-woocommerce' );
		$this->method_description = __(
			'تأیید خودکار پرداخت کارت‌به‌کارت بدون نیاز به ارسال رسید از طریق سرویس واریزیار.',
			'varizyar-woocommerce'
		);
		$this->supports           = array( 'products' );

		$this->init_form_fields();
		$this->init_settings();

		$this->enabled        = (string) $this->get_option( 'enabled', 'no' );
		$this->title          = (string) $this->get_option(
			'title',
			__( 'کارت‌به‌کارت خودکار (واریزیار)', 'varizyar-woocommerce' )
		);
		$this->description    = (string) $this->get_option(
			'description',
			__(
				'مبلغ یکتای سفارش را به شماره کارت نمایش‌داده‌شده واریز کنید؛ سفارش شما ظرف چند ثانیه به صورت خودکار تأیید می‌شود.',
				'varizyar-woocommerce'
			)
		);
		$this->api_url        = rtrim( esc_url_raw( (string) $this->get_option( 'api_url', 'http://backend:8000' ) ), '/' );
		$this->api_key        = sanitize_text_field( (string) $this->get_option( 'api_key', '' ) );
		$this->webhook_secret = sanitize_text_field( (string) $this->get_option( 'webhook_secret', '' ) );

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
	 * Define gateway admin settings fields (FR-30).
	 *
	 * @since 1.0.0
	 */
	public function init_form_fields(): void {
		$webhook_endpoint = function_exists( 'WC' ) && WC()
			? WC()->api_request_url( 'varizyar' )
			: home_url( '/?wc-api=varizyar' );

		$this->form_fields = array(
			'enabled'        => array(
				'title'   => __( 'فعال / غیرفعال', 'varizyar-woocommerce' ),
				'type'    => 'checkbox',
				'label'   => __( 'فعال‌سازی روش پرداخت کارت‌به‌کارت خودکار (واریزیار)', 'varizyar-woocommerce' ),
				'default' => 'yes',
			),
			'title'          => array(
				'title'       => __( 'عنوان در صفحه تسویه', 'varizyar-woocommerce' ),
				'type'        => 'text',
				'description' => __( 'عنوانی که مشتری هنگام انتخاب روش پرداخت مشاهده می‌کند.', 'varizyar-woocommerce' ),
				'default'     => __( 'کارت‌به‌کارت خودکار (واریزیار)', 'varizyar-woocommerce' ),
				'desc_tip'    => true,
			),
			'description'    => array(
				'title'       => __( 'توضیح در صفحه تسویه', 'varizyar-woocommerce' ),
				'type'        => 'textarea',
				'description' => __( 'توضیح کوتاه برای راهنمایی مشتری زیر نام درگاه.', 'varizyar-woocommerce' ),
				'default'     => __(
					'بدون نیاز به ارسال رسید! مبلغ یکتای سفارش را کارت‌به‌کارت کنید تا سفارش شما بلافاصله خودکار تأیید شود.',
					'varizyar-woocommerce'
				),
				'desc_tip'    => true,
			),
			'api_url'        => array(
				'title'       => __( 'آدرس سرور واریزیار', 'varizyar-woocommerce' ),
				'type'        => 'text',
				'description' => __(
					'آدرس پایه API واریزیار بدون اسلش انتهایی (مثال: https://api.varizyar.ir یا در Docker: http://backend:8000).',
					'varizyar-woocommerce'
				),
				'default'     => 'http://backend:8000',
				'placeholder' => 'https://api.varizyar.ir',
			),
			'api_key'        => array(
				'title'       => __( 'کلید API فروشگاه', 'varizyar-woocommerce' ),
				'type'        => 'password',
				'description' => __(
					'کلید vy_live_... تولیدشده در داشبورد واریزیار. این کلید فقط در سرور ذخیره می‌شود و هرگز به مرورگر مشتری فرستاده نمی‌شود.',
					'varizyar-woocommerce'
				),
				'default'     => '',
			),
			'webhook_secret' => array(
				'title'       => __( 'راز امضای وبهوک (Webhook Secret)', 'varizyar-woocommerce' ),
				'type'        => 'password',
				'description' => sprintf(
					/* translators: %s: webhook endpoint URL */
					__(
						'راز whsec_... برای بررسی امضای HMAC-SHA256 وبهوک‌ها. آدرس وبهوک این فروشگاه جهت ثبت در داشبورد واریزیار: <code>%s</code>',
						'varizyar-woocommerce'
					),
					esc_html( $webhook_endpoint )
				),
				'default'     => '',
			),
		);
	}

	/**
	 * Check gateway availability on checkout.
	 *
	 * @since 1.0.0
	 * @return bool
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
	 * @since 1.0.0
	 * @param int $order_id WooCommerce order ID.
	 * @return array<string,string>
	 */
	public function process_payment( $order_id ): array {
		$order = wc_get_order( absint( $order_id ) );
		if ( ! $order instanceof WC_Order ) {
			wc_add_notice( __( 'سفارش یافت نشد. لطفاً دوباره تلاش کنید.', 'varizyar-woocommerce' ), 'error' );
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
	 * @since 1.0.0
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
			$this->log(
				sprintf( 'Payment creation failed for order #%d: %s', $order->get_id(), $response->get_error_message() ),
				'error'
			);
			return $response;
		}

		$new_payment_id = sanitize_text_field( (string) ( $response['id'] ?? '' ) );
		$new_unique     = (int) ( $response['unique_amount'] ?? 0 );

		// Preserve all prior (payment_id => unique_amount) pairs so late-arriving SMS
		// for an earlier expired payment still confirms this order (FR-15 + FR-32).
		$known_raw = (string) $order->get_meta( '_varizyar_known_payments', true );
		$known_map = '' !== $known_raw ? json_decode( $known_raw, true ) : array();
		if ( ! is_array( $known_map ) ) {
			$known_map = array();
		}
		$prev_payment_id = (string) $order->get_meta( '_varizyar_payment_id', true );
		$prev_unique     = (int) $order->get_meta( '_varizyar_unique_amount', true );
		if ( '' !== $prev_payment_id && $prev_unique > 0 && ! isset( $known_map[ $prev_payment_id ] ) ) {
			$known_map[ $prev_payment_id ] = $prev_unique;
		}
		if ( '' !== $new_payment_id && $new_unique > 0 ) {
			$known_map[ $new_payment_id ] = $new_unique;
		}

		$order->update_meta_data( '_varizyar_payment_id', $new_payment_id );
		$order->update_meta_data( '_varizyar_base_amount', (string) (int) ( $response['base_amount'] ?? $amount_toman ) );
		$order->update_meta_data( '_varizyar_unique_amount', (string) $new_unique );
		$order->update_meta_data( '_varizyar_unique_amount_rial', (string) (int) ( $response['unique_amount_rial'] ?? 0 ) );
		$order->update_meta_data( '_varizyar_known_payments', (string) wp_json_encode( $known_map ) );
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
	 * Verify that the current request is authorized to view this order's full card number (NFR-02).
	 *
	 * @since 1.0.0
	 * @param WC_Order $order WooCommerce order.
	 * @return bool
	 */
	private function can_view_order_payment( WC_Order $order ): bool {
		if ( current_user_can( 'manage_woocommerce' ) ) {
			return true;
		}

		$provided_key = isset( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		if ( '' !== $provided_key && $order->key_is_valid( $provided_key ) ) {
			return true;
		}

		$current_user_id = get_current_user_id();
		return $current_user_id > 0 && (int) $order->get_user_id() === $current_user_id;
	}

	/**
	 * Render payment screen on order-pay page (FR-27, FR-28).
	 *
	 * @since 1.0.0
	 * @param int|string $order_id WooCommerce order ID.
	 */
	public function render_receipt_page( $order_id ): void {
		$order = wc_get_order( absint( $order_id ) );
		if ( ! $order instanceof WC_Order ) {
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
	 * @since 1.0.0
	 * @param int|string $order_id WooCommerce order ID.
	 */
	public function render_thankyou_page( $order_id ): void {
		$order = wc_get_order( absint( $order_id ) );
		if ( ! $order instanceof WC_Order ) {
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
	 *
	 * @since 1.0.0
	 * @param WC_Order $order WooCommerce order.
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
		echo '<div class="varizyar-status-pill varizyar-status-pill--ok">' . esc_html__( 'پرداخت کارت‌به‌کارت تأیید شد', 'varizyar-woocommerce' ) . '</div>';
		echo '<p class="varizyar-confirmed-text">';
		echo esc_html(
			sprintf(
				/* translators: %s: confirmed unique amount in Toman */
				__( 'واریز مبلغ %s تومان به صورت خودکار توسط واریزیار تأیید و سفارش شما در حال پردازش است.', 'varizyar-woocommerce' ),
				VarizYar_Currency::format_persian_number( $unique_amount )
			)
		);
		echo '</p></div>';
	}

	/**
	 * Render the Persian RTL card-to-card payment instructions with copy & countdown (FR-27, FR-28).
	 *
	 * @since 1.0.0
	 * @param WC_Order $order WooCommerce order.
	 */
	private function render_payment_box( WC_Order $order ): void {
		if ( ! $this->can_view_order_payment( $order ) ) {
			echo '<div class="woocommerce-error" dir="rtl">' . esc_html__( 'دسترسی به اطلاعات پرداخت این سفارش مجاز نیست.', 'varizyar-woocommerce' ) . '</div>';
			return;
		}

		$payment_id = (string) $order->get_meta( '_varizyar_payment_id', true );
		$expires_at = (string) $order->get_meta( '_varizyar_expires_at', true );
		$is_expired = '' !== $expires_at && false !== strtotime( $expires_at ) && strtotime( $expires_at ) <= time();

		// Nonce-protected renewal of expired payment (FR-32 + WPCS security).
		$renew_requested = isset( $_GET['varizyar_renew'], $_GET['varizyar_nonce'] )
			&& '1' === sanitize_text_field( wp_unslash( $_GET['varizyar_renew'] ) )
			&& false !== wp_verify_nonce(
				sanitize_text_field( wp_unslash( $_GET['varizyar_nonce'] ) ),
				'varizyar_renew_' . $order->get_id()
			);

		if ( '' === $payment_id || ( $is_expired && $renew_requested ) ) {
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

		$renew_url = wp_nonce_url(
			add_query_arg( 'varizyar_renew', '1', $order->get_checkout_payment_url( true ) ),
			'varizyar_renew_' . $order->get_id(),
			'varizyar_nonce'
		);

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

		// FR-28: NEVER expose api_key or webhook_secret to customer browser — ONLY order_id, order_key & WP nonce!
		wp_localize_script(
			'varizyar-payment',
			'VarizYarPaymentConfig',
			array(
				'pollUrl'      => WC()->api_request_url( 'varizyar_status' ),
				'orderId'      => $order->get_id(),
				'orderKey'     => $order->get_order_key(),
				'nonce'        => wp_create_nonce( 'varizyar_status_' . $order->get_id() ),
				'expiresAt'    => $expires_at,
				'returnUrl'    => $order->get_checkout_order_received_url(),
				'renewUrl'     => $renew_url,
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
					<h3 class="varizyar-title"><?php echo esc_html__( 'پرداخت کارت‌به‌کارت خودکار (واریزیار)', 'varizyar-woocommerce' ); ?></h3>
					<p class="varizyar-subtitle"><?php echo esc_html__( 'بدون نیاز به ارسال رسید — تأیید خودکار زیر ۵ ثانیه پس از واریز', 'varizyar-woocommerce' ); ?></p>
				</div>
				<div class="varizyar-timer-badge" aria-live="polite">
					<span class="varizyar-timer-label"><?php echo esc_html__( 'مهلت واریز:', 'varizyar-woocommerce' ); ?></span>
					<strong id="varizyar-countdown" class="varizyar-timer-value" dir="ltr">--:--</strong>
				</div>
			</div>

			<div class="varizyar-alert" role="note">
				<strong><?php echo esc_html__( 'نکته مهم:', 'varizyar-woocommerce' ); ?></strong>
				<?php
				echo esc_html(
					sprintf(
						/* translators: %s: unique amount delta in Toman */
						__( 'لطفاً دقیقاً مبلغ یکتای زیر (شامل +%s تومان کد شناسایی سفارش) را واریز کنید تا سیستم سفارش شما را خودکار تأیید کند.', 'varizyar-woocommerce' ),
						$formatted_delta
					)
				);
				?>
			</div>

			<div class="varizyar-grid">
				<div class="varizyar-field varizyar-field--highlight">
					<span class="varizyar-label"><?php echo esc_html__( 'مبلغ دقیق قابل واریز (تومان)', 'varizyar-woocommerce' ); ?></span>
					<div class="varizyar-value-row">
						<span class="varizyar-amount-main"><?php echo esc_html( $formatted_toman ); ?> <small><?php echo esc_html__( 'تومان', 'varizyar-woocommerce' ); ?></small></span>
						<button type="button" class="varizyar-copy-btn" data-copy="<?php echo esc_attr( (string) $unique_amount ); ?>"><?php echo esc_html__( 'کپی تومان', 'varizyar-woocommerce' ); ?></button>
					</div>
				</div>

				<div class="varizyar-field">
					<span class="varizyar-label"><?php echo esc_html__( 'معادل به ریال (برای همراه بانک / آپ / کارتخوان)', 'varizyar-woocommerce' ); ?></span>
					<div class="varizyar-value-row">
						<span class="varizyar-amount-sub"><?php echo esc_html( $formatted_rial ); ?> <small><?php echo esc_html__( 'ریال', 'varizyar-woocommerce' ); ?></small></span>
						<button type="button" class="varizyar-copy-btn" data-copy="<?php echo esc_attr( (string) $unique_rial ); ?>"><?php echo esc_html__( 'کپی ریال', 'varizyar-woocommerce' ); ?></button>
					</div>
				</div>

				<div class="varizyar-field varizyar-field--full">
					<span class="varizyar-label">
						<?php
						echo esc_html(
							sprintf(
								/* translators: %s: destination bank name */
								__( 'شماره کارت مقصد (بانک %s)', 'varizyar-woocommerce' ),
								$bank_name
							)
						);
						?>
					</span>
					<div class="varizyar-value-row">
						<span class="varizyar-card-number" dir="ltr"><?php echo esc_html( $grouped_card ); ?></span>
						<button type="button" class="varizyar-copy-btn" data-copy="<?php echo esc_attr( $card_number ); ?>"><?php echo esc_html__( 'کپی شماره کارت', 'varizyar-woocommerce' ); ?></button>
					</div>
					<div class="varizyar-holder">
						<?php echo esc_html__( 'به نام:', 'varizyar-woocommerce' ); ?> <strong><?php echo esc_html( $holder_name ); ?></strong>
					</div>
				</div>
			</div>

			<div id="varizyar-status-banner" class="varizyar-status-banner varizyar-status-banner--pending" role="status" aria-live="polite">
				<span class="varizyar-spinner" aria-hidden="true"></span>
				<span id="varizyar-status-text"><?php echo esc_html__( 'در انتظار دریافت پیامک واریز از بانک... این صفحه به صورت خودکار بروزرسانی می‌شود.', 'varizyar-woocommerce' ); ?></span>
			</div>

			<div id="varizyar-expired-actions" class="varizyar-expired-actions" hidden>
				<a href="<?php echo esc_url( $renew_url ); ?>" class="varizyar-renew-btn">
					<?php echo esc_html__( 'دریافت مبلغ یکتای جدید برای این سفارش', 'varizyar-woocommerce' ); ?>
				</a>
			</div>
		</div>
		<?php
	}

	/**
	 * Server-side status polling endpoint called by customer browser with order_id, order_key & nonce (FR-28).
	 *
	 * @since 1.0.0
	 */
	public function handle_status_poll(): void {
		nocache_headers();

		$order_id  = isset( $_GET['order_id'] ) ? absint( $_GET['order_id'] ) : 0;
		$order_key = isset( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : '';
		$nonce     = isset( $_GET['nonce'] ) ? sanitize_text_field( wp_unslash( $_GET['nonce'] ) ) : '';

		if ( $order_id <= 0 || '' === $order_key || '' === $nonce ) {
			wp_send_json_error( array( 'message' => __( 'پارامترهای سفارش نامعتبر است.', 'varizyar-woocommerce' ) ), 400 );
		}

		if ( false === wp_verify_nonce( $nonce, 'varizyar_status_' . $order_id ) ) {
			wp_send_json_error( array( 'message' => __( 'توکن امنیتی نامعتبر است؛ صفحه را رفرش کنید.', 'varizyar-woocommerce' ) ), 403 );
		}

		$order = wc_get_order( $order_id );
		if ( ! $order instanceof WC_Order || ! $order->key_is_valid( $order_key ) ) {
			wp_send_json_error( array( 'message' => __( 'دسترسی به این سفارش مجاز نیست.', 'varizyar-woocommerce' ) ), 403 );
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

		if ( 'pending' === $status && '' !== $expires_at && false !== strtotime( $expires_at ) && strtotime( $expires_at ) <= time() ) {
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
	 *
	 * @since 1.0.0
	 */
	public function handle_webhook(): void {
		nocache_headers();

		$raw_body  = (string) file_get_contents( 'php://input' );
		$signature = isset( $_SERVER['HTTP_X_VARIZYAR_SIGNATURE'] )
			? sanitize_text_field( wp_unslash( $_SERVER['HTTP_X_VARIZYAR_SIGNATURE'] ) )
			: '';
		$timestamp = isset( $_SERVER['HTTP_X_VARIZYAR_TIMESTAMP'] )
			? sanitize_text_field( wp_unslash( $_SERVER['HTTP_X_VARIZYAR_TIMESTAMP'] ) )
			: null;

		$order_loader = static function ( string $order_ref, string $payment_id ) {
			$order_id = absint( $order_ref );
			if ( $order_id > 0 ) {
				$order = wc_get_order( $order_id );
				if ( $order instanceof WC_Order ) {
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
			$order_loader,
			$timestamp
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
	 *
	 * @since 1.0.0
	 * @param string $message Log text (must not contain unmasked PAN or secrets).
	 * @param string $level   WC logger level.
	 */
	private function log( string $message, string $level = 'info' ): void {
		if ( function_exists( 'wc_get_logger' ) ) {
			wc_get_logger()->log( $level, $message, array( 'source' => 'varizyar' ) );
		}
	}
}
