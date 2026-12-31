<?php
/**
 * Clean plugin uninstall handler (woocommerce-plugin-dev standard).
 *
 * @package VarizYar_WooCommerce
 * @since   1.0.0
 */

defined( 'WP_UNINSTALL_PLUGIN' ) || exit;

delete_option( 'woocommerce_varizyar_settings' );
