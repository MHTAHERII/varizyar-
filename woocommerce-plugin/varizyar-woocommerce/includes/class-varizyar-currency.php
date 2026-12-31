<?php
/**
 * Currency normalization and formatting helpers (FR-27, FR-35).
 */

defined( 'ABSPATH' ) || defined( 'VARIZYAR_TESTING' ) || exit;

final class VarizYar_Currency {

	/**
	 * Convert a WooCommerce store amount to integer Toman for VarizYar API (FR-35).
	 *
	 * - IRR (ریال): divide by 10 and round UP (ceil), e.g. 500,001 IRR -> 50,001 Toman.
	 * - IRT (تومان): round UP to integer Toman.
	 * - IRHT (هزار تومان): multiply by 1,000 and round UP.
	 * - IRHR (هزار ریال): multiply by 100 and round UP.
	 *
	 * @param float|int|string $amount   Store order total.
	 * @param string           $currency WooCommerce currency code.
	 * @return int Positive integer Toman amount.
	 * @throws InvalidArgumentException If currency is unsupported or amount <= 0.
	 */
	public static function to_toman( $amount, string $currency ): int {
		$numeric = (float) $amount;
		if ( $numeric <= 0 ) {
			throw new InvalidArgumentException( 'مبلغ سفارش باید بزرگ‌تر از صفر باشد.' );
		}

		$code = strtoupper( trim( $currency ) );

		switch ( $code ) {
			case 'IRR':
				// Avoid IEEE-754 precision artifacts such as 500000.0 / 10 becoming 50000.00000000001.
				$divided = round( $numeric / 10.0, 6 );
				return (int) ceil( $divided );

			case 'IRT':
				return (int) ceil( round( $numeric, 6 ) );

			case 'IRHT':
				return (int) ceil( round( $numeric * 1000.0, 6 ) );

			case 'IRHR':
				return (int) ceil( round( $numeric * 100.0, 6 ) );

			default:
				throw new InvalidArgumentException(
					sprintf( 'واحد پول «%s» توسط واریزیار پشتیبانی نمی‌شود (فقط تومان و ریال مجاز است).', $code )
				);
		}
	}

	/**
	 * Convert integer Toman to Rial.
	 */
	public static function toman_to_rial( int $toman ): int {
		return $toman * 10;
	}

	/**
	 * Format integer with thousand separators and Persian digits (NFR-06).
	 */
	public static function format_persian_number( int $number ): string {
		$formatted = number_format( $number, 0, '.', '٬' );
		return self::to_persian_digits( $formatted );
	}

	/**
	 * Group a 16-digit card number as XXXX-XXXX-XXXX-XXXX.
	 */
	public static function format_card_number( string $card_number ): string {
		$digits = preg_replace( '/\D+/', '', $card_number );
		if ( ! is_string( $digits ) || strlen( $digits ) !== 16 ) {
			return $card_number;
		}
		return implode( '-', str_split( $digits, 4 ) );
	}

	/**
	 * Mask a card number for safe logging (NFR-02).
	 */
	public static function mask_card_number( string $card_number ): string {
		$digits = preg_replace( '/\D+/', '', $card_number );
		if ( ! is_string( $digits ) || strlen( $digits ) < 4 ) {
			return '****-****-****-****';
		}
		return '****-****-****-' . substr( $digits, -4 );
	}

	/**
	 * Convert ASCII numerals to Persian numerals.
	 */
	public static function to_persian_digits( string $value ): string {
		return strtr(
			$value,
			array(
				'0' => '۰',
				'1' => '۱',
				'2' => '۲',
				'3' => '۳',
				'4' => '۴',
				'5' => '۵',
				'6' => '۶',
				'7' => '۷',
				'8' => '۸',
				'9' => '۹',
			)
		);
	}
}
