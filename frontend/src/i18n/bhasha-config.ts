/**
 * bhasha-js Configuration
 * 11 Indian Scheduled Languages Support + Browser Translation
 * 
 * Strategy: Use hardcoded i18n for UI + Browser-native translation for all content
 * Browser translations (Chrome, Edge, Firefox) handle:
 * - Database content (alerts, products, prices)
 * - Real-time data (MQTT, notifications)
 * - All 100+ languages worldwide including regional Indian languages
 * 
 * Languages removed:
 * - Nepali (ne): Not supported by AWS, only 3M speakers in India
 * - Sinhala (si): Sri Lankan language, not Indian
 */

export const SUPPORTED_LANGUAGES = {
  en: "English",
  hi: "हिन्दी",
  mr: "मराठी",
  or: "ଓଡ଼ିଆ",
  kn: "ಕನ್ನಡ",
  gu: "ગુજરાતી",
  ta: "தமிழ்",
  te: "తెలుగు",
  ml: "മലയാളം",
  bn: "বাংলা",
  pa: "ਪੰਜਾਬੀ",
  ur: "اردو",
};

export const DEFAULT_LANGUAGE = "en";

export type LanguageCode = keyof typeof SUPPORTED_LANGUAGES;
