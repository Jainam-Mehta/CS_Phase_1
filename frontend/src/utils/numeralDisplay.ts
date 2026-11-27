/**
 * Global numeric display utility for automatic numeral translation
 * Maps ASCII digits 0-9 into native Indic numerals accurately without distortion.
 */

export type LanguageCode = 'en' | 'hi' | 'mr' | 'or' | 'kn' | 'gu' | 'ta' | 'te' | 'ml' | 'bn' | 'pa' | 'ur';

// Accurate native numeral mappings for all 12 Indian languages
export const NUMERAL_MAPS: Record<LanguageCode, string[]> = {
  en: ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9'],
  hi: ['०', '१', '२', '३', '४', '५', '६', '७', '८', '९'], // Devanagari (Hindi)
  mr: ['०', '१', '२', '३', '४', '५', '६', '७', '८', '९'], // Marathi
  or: ['୦', '୧', '୨', '୩', '୪', '୫', '୬', '୭', '୮', '୯'], // Odia
  kn: ['೦', '೧', '೨', '೩', '೪', '೫', '೬', '೭', '೮', '೯'], // Kannada
  gu: ['૦', '૧', '૨', '૩', '૪', '૫', '૬', '૭', '૮', '૯'], // Gujarati
  ta: ['௦', '௧', '௨', '௩', '௪', '௫', '௬', '௭', '௮', '௯'], // Tamil
  te: ['౦', '౧', '౨', '౩', '౪', '౫', '౬', '౭', '౮', '౯'], // Telugu
  ml: ['൦', '൧', '൨', '൩', '൪', '൫', '൬', '൭', '൮', '൯'], // Malayalam
  bn: ['০', '১', '২', '৩', '৪', '৫', '৬', '৭', '৮', '৯'], // Bengali
  pa: ['੦', '੧', '੨', '੩', '੪', '੫', '੬', '੭', '੮', '੯'], // Punjabi
  ur: ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'], // Urdu
};

/**
 * Character-by-character single-pass conversion to prevent digit corruption or double replacement
 */
export function convertNumerals(text: string | number, language: LanguageCode): string {
  if (language === 'en' || !text) return String(text);

  const targetMap = NUMERAL_MAPS[language];
  if (!targetMap) return String(text);

  const str = String(text);
  let res = '';
  for (let i = 0; i < str.length; i++) {
    const code = str.charCodeAt(i);
    // ASCII '0' is 48, '9' is 57
    if (code >= 48 && code <= 57) {
      res += targetMap[code - 48];
    } else {
      res += str[i];
    }
  }
  return res;
}


/**
 * Convert numerals in percentage strings
 */
export function convertPercentage(value: string | number, language: LanguageCode): string {
  if (language === 'en') return String(value);
  
  const percentStr = String(value);
  if (!percentStr.includes('%')) {
    return convertNumerals(percentStr, language) + '%';
  }
  return convertNumerals(percentStr.replace('%', ''), language) + '%';
}

/**
 * Convert currency values
 */
export function convertCurrency(amount: number | string, language: LanguageCode): string {
  if (language === 'en') return `₹${amount}`;
  
  const amountStr = String(amount).replace(/,/g, '');
  return `₹${convertNumerals(amountStr, language)}`;
}

/**
 * Convert temperature/humidity display
 */
export function convertMeasurement(value: number | string, unit: string, language: LanguageCode): string {
  if (language === 'en') return `${value}${unit}`;
  
  return `${convertNumerals(value, language)}${unit}`;
}

/**
 * Format numbers with thousands separator and convert to target script
 */
export function formatLocaleNumber(num: number, language: LanguageCode): string {
  const formatted = num.toLocaleString('en-IN');
  return convertNumerals(formatted, language);
}

/**
 * Format numbers with decimals
 */
export function formatDecimal(num: number, decimals: number, language: LanguageCode): string {
  const formatted = num.toFixed(decimals);
  return convertNumerals(formatted, language);
}
