import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import translations from '../i18n/translations.json';

interface LanguageStore {
  language: string;
  setLanguage: (lang: string) => void;
  t: (key: string, fallback?: string) => string;
}

// 14 Indian Scheduled Languages
const SUPPORTED_LANGUAGES = {
  hi: { name: 'Hindi', native: 'हिंदी' },
  mr: { name: 'Marathi', native: 'मराठी' },
  kn: { name: 'Kannada', native: 'ಕನ್ನಡ' },
  gu: { name: 'Gujarati', native: 'ગુજરાતી' },
  ta: { name: 'Tamil', native: 'தமிழ்' },
  te: { name: 'Telugu', native: 'తెలుగు' },
  ml: { name: 'Malayalam', native: 'മലയാളം' },
  bn: { name: 'Bengali', native: 'বাংলা' },
  ne: { name: 'Nepali', native: 'नेपाली' },
  pa: { name: 'Punjabi', native: 'ਪੰਜਾਬੀ' },
  ur: { name: 'Urdu', native: 'اردو' },
  si: { name: 'Sinhala', native: 'සිංහල' },
} as const;

type LanguageCode = keyof typeof SUPPORTED_LANGUAGES;

const getTranslation = (lang: string, key: string, fallback?: string): string => {
  // Normalize language code
  const normalizedLang = lang as LanguageCode;
  
  if (!normalizedLang || !(normalizedLang in SUPPORTED_LANGUAGES)) {
    return fallback || key;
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
  
  // Fallback to Hindi if language not found
  if (current && typeof current === 'object' && 'hi' in current) {
    return current.hi || fallback || key;
  }
  
  return fallback || key;
};

export const useLanguageStore = create<LanguageStore>()(
  persist(
    (set, get) => ({
      language: (typeof window !== 'undefined' && localStorage.getItem('bhasha-language')) 
        ? localStorage.getItem('bhasha-language') || 'hi'
        : 'hi',
      setLanguage: (lang: string) => {
        if (lang in SUPPORTED_LANGUAGES) {
          console.log('Language changed to:', lang);
          set({ language: lang });
          localStorage.setItem('bhasha-language', lang);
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
