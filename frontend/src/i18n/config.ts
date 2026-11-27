// Import all translation files
import enTranslations from './locales/en.json';
import hiTranslations from './locales/hi.json';
import mrTranslations from './locales/mr.json';
import knTranslations from './locales/kn.json';
import guTranslations from './locales/gu.json';
import taTranslations from './locales/ta.json';
import teTranslations from './locales/te.json';
import mlTranslations from './locales/ml.json';
import asTranslations from './locales/as.json';
import bnTranslations from './locales/bn.json';
import boTranslations from './locales/bo.json';
import doTranslations from './locales/do.json';
import koTranslations from './locales/ko.json';
import conTranslations from './locales/con.json';
import maiTranslations from './locales/mai.json';
import manTranslations from './locales/man.json';
import neTranslations from './locales/ne.json';
import orTranslations from './locales/or.json';
import paTranslations from './locales/pa.json';
import saTranslations from './locales/sa.json';
import sanTranslations from './locales/san.json';
import urTranslations from './locales/ur.json';

// 22 Official Scheduled Languages of India
export const SUPPORTED_LANGUAGES = {
  en: { name: 'English', native: 'English' },
  hi: { name: 'Hindi', native: 'हिंदी' },
  mr: { name: 'Marathi', native: 'मराठी' },
  kn: { name: 'Kannada', native: 'ಕನ್ನಡ' },
  gu: { name: 'Gujarati', native: 'ગુજરાતી' },
  ta: { name: 'Tamil', native: 'தமிழ்' },
  te: { name: 'Telugu', native: 'తెలుగు' },
  ml: { name: 'Malayalam', native: 'മലയാളം' },
  as: { name: 'Assamese', native: 'অসমীয়া' },
  bn: { name: 'Bengali', native: 'বাংলা' },
  bo: { name: 'Bodo', native: 'बड़ो' },
  do: { name: 'Dogri', native: 'डोगरी' },
  ko: { name: 'Konkani', native: 'कोंकणी' },
  con: { name: 'Kashmiri', native: 'کشمیری' },
  mai: { name: 'Maithili', native: 'मैथिली' },
  man: { name: 'Manipuri (Meitei)', native: 'মৈতৈলোল' },
  ne: { name: 'Nepali', native: 'नेपाली' },
  or: { name: 'Odia', native: 'ଓଡ଼ିଆ' },
  pa: { name: 'Punjabi', native: 'ਪੰਜਾਬੀ' },
  sa: { name: 'Sanskrit', native: 'संस्कृतम्' },
  san: { name: 'Santali', native: 'ᱥᱟᱱᱛᱟᱲᱤ' },
  ur: { name: 'Urdu', native: 'اردو' },
} as const;

export type LanguageCode = keyof typeof SUPPORTED_LANGUAGES;

export const translations: Record<string, any> = {
  en: enTranslations,
  hi: hiTranslations,
  mr: mrTranslations,
  kn: knTranslations,
  gu: guTranslations,
  ta: taTranslations,
  te: teTranslations,
  ml: mlTranslations,
  as: asTranslations,
  bn: bnTranslations,
  bo: boTranslations,
  do: doTranslations,
  ko: koTranslations,
  con: conTranslations,
  mai: maiTranslations,
  man: manTranslations,
  ne: neTranslations,
  or: orTranslations,
  pa: paTranslations,
  sa: saTranslations,
  san: sanTranslations,
  ur: urTranslations,
};

export const getTranslation = (lang: string, key: string, fallback?: string): string => {
  if (!lang || !translations[lang]) {
    lang = 'en';
  }

  const keys = key.split('.');
  let value: any = translations[lang];
  
  for (const k of keys) {
    value = value?.[k];
    if (!value) break;
  }
  
  // Fallback to English
  if (!value && lang !== 'en') {
    value = translations.en;
    for (const k of keys) {
      value = value?.[k];
      if (!value) break;
    }
  }
  
  return value || fallback || key;
};
