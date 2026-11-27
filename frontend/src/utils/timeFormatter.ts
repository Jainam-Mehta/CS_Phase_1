import type { LanguageCode } from './numeralConverter';

/**
 * Language-specific translations for AM/PM (time period indicators)
 * These are translated BEFORE Google Translate can mistranslate them
 */
export const TIME_PERIOD_TRANSLATIONS: Record<LanguageCode, { am: string; pm: string }> = {
  en: { am: 'am', pm: 'pm' },
  hi: { am: 'सुबह', pm: 'शाम' },        // Hindi: morning / evening
  mr: { am: 'सकाळ', pm: 'संध्या' },      // Marathi: morning / evening
  or: { am: 'ଏ.ମ.', pm: 'ପି.ଏମ.' },     // Odia: a.m. / p.m. (abbreviated)
  kn: { am: 'ಪೂರ್ವ', pm: 'ಸಂಧ್ಯಾ' },     // Kannada: morning / evening
  gu: { am: 'સવાર', pm: 'સાંજ' },       // Gujarati: morning / evening
  ta: { am: 'ಮೀಧಿನ', pm: 'ರಾತ್ರಿ' },   // Tamil: morning / night
  te: { am: 'ఉదయం', pm: 'సాయంత్రం' },   // Telugu: morning / evening
  ml: { am: 'രാവിലെ', pm: 'സന്ധ്യ' },   // Malayalam: morning / evening
  bn: { am: 'সকাল', pm: 'সন্ধ্যা' },     // Bengali: morning / evening
  pa: { am: 'ਸਵੇਰ', pm: 'ਸ਼ਾਮ' },       // Punjabi: morning / evening
  ur: { am: 'صبح', pm: 'شام' },        // Urdu: morning / evening
};

/**
 * Format time with language-specific am/pm translations
 * Usage: formatTimeWithLanguage(new Date(), 'en') => "02:30:45 pm"
 *        formatTimeWithLanguage(new Date(), 'hi') => "02:30:45 शाम"
 */
export function formatTimeWithLanguage(
  date: Date,
  language: LanguageCode
): string {
  // Get the time in 12-hour format
  const timeStr = date.toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true
  });

  // Extract the time part and am/pm indicator
  const parts = timeStr.match(/(\d{2}:\d{2}:\d{2})\s(am|pm)/i);
  if (!parts) return timeStr;

  const [, timePart, period] = parts;
  const periodLower = period.toLowerCase();
  const timePeriodMap = TIME_PERIOD_TRANSLATIONS[language];

  if (!timePeriodMap) return timeStr;

  // Replace am/pm with language-specific translation
  const translatedPeriod = periodLower === 'am' ? timePeriodMap.am : timePeriodMap.pm;
  return `${timePart} ${translatedPeriod}`;
}

/**
 * Format date to locale string (e.g., "11/27/2026")
 */
export function formatDateWithLanguage(
  date: Date,
  language: LanguageCode
): string {
  // For now, just use the browser's locale date formatting
  // Google Translate will handle date translations
  return date.toLocaleDateString('en-IN');
}
