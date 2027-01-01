/**
 * What the browser accepts in a field for an amount: "1200", "12,5", "1,200" and "1,200.50".
 * The API keeps four decimals.
 */
export const AMOUNT = String.raw`\d{1,11}([.,]\d{1,4})?|[1-9]\d{0,2}(,\d{3})+(\.\d{1,4})?`;

const WITH_THOUSANDS = /^[1-9]\d{0,2}(,\d{3})+(\.\d{1,4})?$/;

/**
 * An amount as somebody typed it, with a point for the decimals. What is no amount stays as it
 * is, and the field or the API refuses it.
 *
 * "1,200" is a thousand and two hundred, because nobody types three digits of cents. "1.235"
 * stays what it is: that is how a stored amount comes back in its own form.
 */
export function plainAmount(text: string): string {
  const plain = text.trim();
  return WITH_THOUSANDS.test(plain) ? plain.replaceAll(",", "") : plain.replace(",", ".");
}
