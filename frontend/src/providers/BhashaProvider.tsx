import React, { type ReactNode, createContext, useContext, useState, useEffect } from 'react';
import { SUPPORTED_LANGUAGES, DEFAULT_LANGUAGE } from '@/i18n/bhasha-config';
import translations from '@/i18n/translations.json';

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
 * Mode 1: Bundled (preloaded translations)
 */
export const BhashaProvider: React.FC<BhashaProviderProps> = ({ children }) => {
  const [currentLanguage, setCurrentLanguage] = useState<string>(() => {
    // Get stored language or default
    return localStorage.getItem('bhasha-language') || DEFAULT_LANGUAGE;
  });

  useEffect(() => {
    localStorage.setItem('bhasha-language', currentLanguage);
  }, [currentLanguage]);

  const t = (key: string): string => {
    // Navigate through nested translation structure
    // Format: "section.key" e.g., "owner.dashboard.title"
    const keys = key.split('.');
    let current: any = translations;
    
    for (const k of keys) {
      if (!current || typeof current !== 'object') {
        return key; // Fallback to key if path breaks
      }
      current = current[k];
    }
    
    // Get language-specific translation
    if (current && typeof current === 'object' && currentLanguage in current) {
      return current[currentLanguage] || key;
    }
    
    // Fallback to Hindi if language not found
    if (current && typeof current === 'object' && 'hi' in current) {
      return current.hi || key;
    }
    
    return key;
  };

  const setLanguage = (lang: string) => {
    if (lang in translations) {
      setCurrentLanguage(lang);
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
