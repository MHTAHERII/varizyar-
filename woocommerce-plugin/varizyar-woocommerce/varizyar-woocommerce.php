<?php
/**
 * Plugin Name:       واریزیار — پرداخت کارت‌به‌کارت خودکار ووکامرس
 * Plugin URI:        https://github.com/MHTAHERII/varizyar-
 * Description:       تأیید خودکار پرداخت‌های کارت‌به‌کارت ووکامرس با مبلغ یکتا و وبهوک امضاشده (HMAC-SHA256) بدون نیاز به ارسال رسید.
 * Version:           1.0.0
 * Author:            تیم واریزیار (BuildUp Challenge)
 * Requires at least: 6.2
 * Requires PHP:      8.0
 * WC requires at least: 7.5
 * WC tested up to:   9.6
 * Text Domain:       varizyar-woocommerce
 */

defined( 'ABSPATH' ) || exit;

define( 'VARIZYAR_WC_VERSION', '1.0.0' );
define( 'VARIZYAR_WC_PLUGIN_FILE', __FILE__ );
define( 'VARIZYAR_WC_PLUGIN_DIR', plugin_dir_path( __FILE__ ) );
define( 'VARIZYAR_WC_PLUGIN_URL', plugin_dir_url( __FILE__ ) );

require_once VARIZYAR_WC_PLUGIN_DIR . 'includes/class-varizyar-currency.php';
require_once VARIZYAR_WC_PLUGIN_DIR . 'includes/class-varizyar-signature.php';
require_once VARIZYAR_WC_PLUGIN_DIR . 'includes/class-varizyar-api-client.php';

/**
 * Declare WooCommerce High-Performance Order Storage (HPOS) & Checkout Blocks compatibility.
 */
add_action(
	'before_woocommerce_init',
	static function () {
		if ( class_exists( \Automattic\WooCommerce\Utilities\FeaturesUtil::class ) ) {
			\Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility(
				'custom_order_tables',
				VARIZYAR_WC_PLUGIN_FILE,
				true
			);
			\Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility(
				'cart_checkout_blocks',
				VARIZYAR_WC_PLUGIN_FILE,
				true
			);
		}
	}
);

/**
 * Load gateway class once WooCommerce is active.
 */
add_action(
	'plugins_loaded',
	static function () {
		if ( ! class_exists( 'WC_Payment_Gateway' ) ) {
			add_action(
				'admin_notices',
				static function () {
					echo '<div class="notice notice-error"><p>';
					echo esc_html__( 'افزونه واریزیار برای اجرا نیازمند فعال بودن ووکامرس (WooCommerce) است.', 'varizyar-woocommerce' );
					echo '</p></div>';
				}
			);
			return;
		}

		require_once VARIZYAR_WC_PLUGIN_DIR . 'includes/class-varizyar-gateway.php';

		add_filter(
			'woocommerce_payment_gateways',
			static function ( array $gateways ): array {
				$gateways[] = 'VarizYar_WC_Gateway';
				return $gateways;
			}
		);
	},
	11
);

/**
 * Register WooCommerce Checkout Blocks support.
 */
add_action(
	'woocommerce_blocks_loaded',
	static function () {
		if ( ! class_exists( \Automattic\WooCommerce\Blocks\Payments\Integrations\AbstractPaymentMethodType::class ) ) {
			return;
		}
		require_once VARIZYAR_WC_PLUGIN_DIR . 'includes/class-varizyar-blocks.php';

		add_action(
			'woocommerce_blocks_payment_method_type_registration',
			static function ( \Automattic\WooCommerce\Blocks\Payments\PaymentMethodRegistry $registry ) {
				$registry->register( new VarizYar_WC_Blocks_Support() );
			}
		);
	}
);

/**
 * Add direct "تنظیمات" link on the Plugins admin list.
 */
add_filter(
	'plugin_action_links_' . plugin_basename( __FILE__ ),
	static function ( array $links ): array {
		$settings_url = admin_url( 'admin.php?page=wc-settings&tab=checkout&section=varizyar' );
		array_unshift(
			$links,
			'<a href="' . esc_url( $settings_url ) . '">' . esc_html__( 'تنظیمات', 'varizyar-woocommerce' ) . '</a>'
		);
		return $links;
	}
);
