<?php
/**
 * WooCommerce Checkout Blocks support for VarizYar (FR-26, FR-28).
 *
 * Exposes ONLY public title and description to the browser (never API key or webhook secret).
 */

defined( 'ABSPATH' ) || exit;

use Automattic\WooCommerce\Blocks\Payments\Integrations\AbstractPaymentMethodType;

final class VarizYar_WC_Blocks_Support extends AbstractPaymentMethodType {

	protected $name = 'varizyar';

	public function initialize(): void {
		$this->settings = get_option( 'woocommerce_varizyar_settings', array() );
	}

	public function is_active(): bool {
		$enabled = $this->get_setting( 'enabled', 'no' );
		$api_url = trim( (string) $this->get_setting( 'api_url', '' ) );
		$api_key = trim( (string) $this->get_setting( 'api_key', '' ) );
		return 'yes' === $enabled && '' !== $api_url && '' !== $api_key;
	}

	public function get_payment_method_script_handles(): array {
		wp_register_script(
			'varizyar-blocks-integration',
			VARIZYAR_WC_PLUGIN_URL . 'assets/js/varizyar-blocks.js',
			array( 'wc-blocks-registry', 'wc-settings', 'wp-element', 'wp-html-entities' ),
			VARIZYAR_WC_VERSION,
			true
		);
		return array( 'varizyar-blocks-integration' );
	}

	public function get_payment_method_data(): array {
		return array(
			'title'       => (string) $this->get_setting( 'title', 'کارت‌به‌کارت خودکار (واریزیار)' ),
			'description' => (string) $this->get_setting(
				'description',
				'مبلغ یکتای سفارش را کارت‌به‌کارت کنید تا سفارش شما بلافاصله خودکار تأیید شود.'
			),
			'supports'    => array( 'products' ),
		);
	}
}
