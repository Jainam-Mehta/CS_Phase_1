import React from 'react';
import { useLanguageStore } from '../../stores/useLanguageStore';
import { convertNumerals } from '../../utils/numeralDisplay';
import type { LanguageCode } from '../../utils/numeralConverter';

interface NumericDisplayProps {
  value: number | string;
  decimals?: number;
  currencySymbol?: string;  // e.g., '₹'
  className?: string;
}

/**
 * Component that handles numeric translation properly during render
 * This avoids all MutationObserver race conditions with React
 * 
 * Usage:
 * <NumericDisplay value={45.50} currencySymbol="₹" decimals={2} />
 * Output in Gujarati: ₹૪૫.૫૦
 */
export const NumericDisplay: React.FC<NumericDisplayProps> = ({
  value,
  decimals = 2,
  currencySymbol,
  className
}) => {
  const { language } = useLanguageStore();

  // Format the numeric value
  let displayValue: string;
  
  if (typeof value === 'string') {
    displayValue = value;
  } else if (decimals !== undefined) {
    displayValue = value.toLocaleString('en-IN', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals
    });
  } else {
    displayValue = value.toLocaleString('en-IN');
  }

  // Convert to target language numerals
  const convertedValue = convertNumerals(displayValue, language as LanguageCode);

  return (
    <span className={className} data-numeric-display={language}>
      {currencySymbol}{convertedValue}
    </span>
  );
};

/**
 * Display percentage values with proper numeric conversion
 */
export const PercentageDisplay: React.FC<{
  value: number;
  decimals?: number;
  className?: string;
}> = ({ value, decimals = 1, className }) => {
  const { language } = useLanguageStore();

  const displayValue = value.toFixed(decimals);
  const convertedValue = convertNumerals(displayValue, language as LanguageCode);

  return (
    <span className={className}>
      {convertedValue}%
    </span>
  );
};

/**
 * Display date/time values with proper numeric conversion AND language-specific am/pm
 */
export const DateTimeDisplay: React.FC<{
  value: Date | string;
  format?: 'date' | 'time' | 'datetime';
  className?: string;
}> = ({ value, format = 'datetime', className }) => {
  const { language } = useLanguageStore();

  const date = typeof value === 'string' ? new Date(value) : value;

  // Import time period translations
  const TIME_PERIOD_TRANSLATIONS: Record<string, { am: string; pm: string }> = {
    en: { am: 'a.m.', pm: 'p.m.' },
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

  let displayValue = '';
  if (format === 'date') {
    displayValue = date.toLocaleDateString('en-IN');
  } else if (format === 'time') {
    const timeStr = date.toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: true
    });
    
    // Replace am/pm with language-specific translations
    const timePeriodMap = TIME_PERIOD_TRANSLATIONS[language] || TIME_PERIOD_TRANSLATIONS['en'];
    displayValue = timeStr
      .replace(/\ba\.?m\.?\b/i, timePeriodMap.am)
      .replace(/\bp\.?m\.?\b/i, timePeriodMap.pm);
  } else {
    const dateStr = date.toLocaleDateString('en-IN');
    const timeStr = date.toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: true
    });
    
    // Replace am/pm with language-specific translations
    const timePeriodMap = TIME_PERIOD_TRANSLATIONS[language] || TIME_PERIOD_TRANSLATIONS['en'];
    const timeFormatted = timeStr
      .replace(/\ba\.?m\.?\b/i, timePeriodMap.am)
      .replace(/\bp\.?m\.?\b/i, timePeriodMap.pm);
    displayValue = `${dateStr}, ${timeFormatted}`;
  }

  const convertedValue = convertNumerals(displayValue, language as LanguageCode);

  return (
    <span className={className}>
      {convertedValue}
    </span>
  );
};
