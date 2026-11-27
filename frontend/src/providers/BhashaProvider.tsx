import React, { type ReactNode, createContext, useContext, useState, useEffect } from 'react';
import { SUPPORTED_LANGUAGES, DEFAULT_LANGUAGE } from '@/i18n/bhasha-config';
import translations from '@/i18n/translations.json';
import { triggerBrowserTranslation } from '@/utils/browserTranslation';

interface BhashaContextType {
  t: (key: string) => string;
  currentLanguage: string;
  setLanguage: (lang: string) => void;
  languages: typeof SUPPORTED_LANGUAGES;
}

const BhashaContext = createContext<BhashaContextType | undefined>(undefined);

interface BhashaProviderProps {
  children: ReactNode;
}

/**
 * Bhasha Provider - Wraps app with i18n support
 * Mode 1: Bundled (preloaded translations via translations.json)
 * Mode 2: Browser Translation (via Google Translate for database content)
 */
export const BhashaProvider: React.FC<BhashaProviderProps> = ({ children }) => {
  const [currentLanguage, setCurrentLanguageState] = useState<string>(() => {
    // Get stored language or default
    return localStorage.getItem('bhasha-language') || DEFAULT_LANGUAGE;
  });

  useEffect(() => {
    localStorage.setItem('bhasha-language', currentLanguage);
    
    // Trigger browser translation
    if (currentLanguage) {
      console.log('🌐 Language changed to:', currentLanguage);
      triggerBrowserTranslation('en', currentLanguage);
    }
  }, [currentLanguage]);

  const t = (key: string): string => {
    // If using browser translation (non-English), return English text only
    // Let Google Translate handle the translation
    if (currentLanguage !== 'en') {
      // Navigate through nested translation structure to get ENGLISH text only
      const keys = key.split('.');
      let current: any = translations;
      
      for (const k of keys) {
        if (!current || typeof current !== 'object') {
          return key;
        }
        current = current[k];
      }
      
      // Always return English version for browser translation to pick up
      if (current && typeof current === 'object' && 'en' in current) {
        return current.en || key;
      }
      
      return key;
    }

    // For English, use hardcoded translations as normal
    const keys = key.split('.');
    let current: any = translations;
    
    for (const k of keys) {
      if (!current || typeof current !== 'object') {
        return key;
      }
      current = current[k];
    }
    
    if (current && typeof current === 'object' && 'en' in current) {
      return current.en || key;
    }
    
    return key;
  };

  const setLanguage = (lang: string) => {
    if (lang in SUPPORTED_LANGUAGES) {
      setCurrentLanguageState(lang);
    }
  };

  return (
    <BhashaContext.Provider value={{ t, currentLanguage, setLanguage, languages: SUPPORTED_LANGUAGES }}>
      {children}
    </BhashaContext.Provider>
  );
};

/**
 * Hook to use translations anywhere in the app
 */
export const useAppTranslation = () => {
  const context = useContext(BhashaContext);
  if (!context) {
    throw new Error('useAppTranslation must be used within BhashaProvider');
  }
  return context;
};
