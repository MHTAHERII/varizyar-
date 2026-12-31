<?php
/**
 * Fail-closed HMAC-SHA256 webhook signature verifier (FR-19, FR-29, NFR-02).
 */

defined( 'ABSPATH' ) || defined( 'VARIZYAR_TESTING' ) || exit;

final class VarizYar_Signature {

	/**
	 * Compute hex HMAC-SHA256 signature of raw request bytes.
	 */
	public static function sign( string $raw_body, string $secret ): string {
		return hash_hmac( 'sha256', $raw_body, $secret );
	}

	/**
	 * Constant-time fail-closed signature verification.
	 *
	 * Rejects empty secrets or empty signatures immediately.
	 */
	public static function verify( string $raw_body, string $secret, string $provided_signature ): bool {
		$secret    = trim( $secret );
		$signature = strtolower( trim( $provided_signature ) );

		if ( '' === $secret || '' === $signature ) {
			return false;
		}

		// Strip optional "sha256=" prefix if ever introduced.
		if ( str_starts_with( $signature, 'sha256=' ) ) {
			$signature = substr( $signature, 7 );
		}

		$expected = self::sign( $raw_body, $secret );
		return hash_equals( $expected, $signature );
	}
}
