import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import translations from '../i18n/translations.json';
import { triggerBrowserTranslation } from '../utils/browserTranslation';

interface LanguageStore {
  language: string;
  setLanguage: (lang: string) => void;
  t: (key: string, fallback?: string) => string;
}

// 11 Core Indian Scheduled Languages (excluding Nepali & Sinhala)
// Note: translations.json still has ne/si entries for backward compat,
// but they're hidden from the language selector
const SUPPORTED_LANGUAGES = {
  en: { name: 'English', native: 'English' },
  hi: { name: 'Hindi', native: 'हिंदी' },
  mr: { name: 'Marathi', native: 'मराठी' },
  or: { name: 'Odia', native: 'ଓଡ଼ିଆ' },
  kn: { name: 'Kannada', native: 'ಕನ್ನಡ' },
  gu: { name: 'Gujarati', native: 'ગુજરાતી' },
  ta: { name: 'Tamil', native: 'தமிழ்' },
  te: { name: 'Telugu', native: 'తెలుగు' },
  ml: { name: 'Malayalam', native: 'മലയാളം' },
  bn: { name: 'Bengali', native: 'বাংলা' },
  pa: { name: 'Punjabi', native: 'ਪੰਜਾਬੀ' },
  ur: { name: 'Urdu', native: 'اردو' },
} as const;

type LanguageCode = keyof typeof SUPPORTED_LANGUAGES;

const getTranslation = (lang: string, key: string, fallback?: string): string => {
  // Normalize language code
  let normalizedLang = lang as LanguageCode | 'en';
  
  if (!normalizedLang || !(normalizedLang in SUPPORTED_LANGUAGES)) {
    normalizedLang = 'en'; // Default to English
  }

  // Navigate through nested translation structure
  // Format: "section.key" e.g., "owner.dashboard.title"
  const keys = key.split('.');
  let current: any = translations;
  
  for (const k of keys) {
    if (!current || typeof current !== 'object') {
      return fallback || key; // Fallback to key if path breaks
    }
    current = current[k];
  }
  
  // Get language-specific translation
  if (current && typeof current === 'object' && normalizedLang in current) {
    return current[normalizedLang] || fallback || key;
  }
  
  // For English or if language not found, try to return English version
  if (current && typeof current === 'object' && 'en' in current) {
    return current.en || fallback || key;
  }
  
  // Ultimate fallback: return the key itself
  return fallback || key;
};

export const useLanguageStore = create<LanguageStore>()(
  persist(
    (set, get) => ({
      language: (typeof window !== 'undefined' && localStorage.getItem('bhasha-language')) 
        ? localStorage.getItem('bhasha-language') || 'en'
        : 'en',
      setLanguage: (lang: string) => {
        if (lang in SUPPORTED_LANGUAGES) {
          console.log('🌐 Language changed to:', lang);
          set({ language: lang });
          localStorage.setItem('bhasha-language', lang);
          
          // Trigger browser translation invisibly
          // User just sees everything translated—they don't know about browser translation
          if (typeof window !== 'undefined') {
            console.log('🌍 Triggering browser translation to', lang);
            triggerBrowserTranslation('en', lang);
          }
        }
      },
      t: (key: string, fallback?: string) => {
        const { language } = get();
        const translation = getTranslation(language, key, fallback);
        return translation;
      }
    }),
    {
      name: 'language-store',
    }
  )
);
