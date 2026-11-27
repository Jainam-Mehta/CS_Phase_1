# Global Numeric Translation System

## Overview

The 1Accord cold chain platform now supports automatic translation of **ALL numerals** to target language scripts globally across the entire app. When a user selects a language, every number on the page automatically converts to the target language's numeral system.

**Example:** When user selects Gujarati:
- Market prices: `₹120/kg` → `₹૧૨૦/kg` (120 → १२०)
- Quantities: `100 kg` → `૧૦૦ kg`
- Percentages: `+5%` → `+૫%`
- Temperatures: `12.5°C` → `૧૨.૫°C`

## Architecture

### Three-Layer Approach

1. **Global Provider** (`NumericTranslationProvider`)
   - Automatically converts ALL text nodes containing numerals
   - Uses MutationObserver to handle dynamically added content
   - Works transparently without component modifications

2. **Component Utilities** (`NumericDisplay`)
   - Optional wrapper component for explicit numeric displays
   - Useful for prices, percentages, measurements
   - Fine-grained control when needed

3. **Hook-Based Access** (`useNumericTranslation`, `numeralDisplay.ts`)
   - Custom hooks for elements that need dynamic conversion
   - Direct conversion functions for programmatic use

## Supported Languages

| Language | Code | Sample Numerals | Sample Text |
|----------|------|-----------------|-------------|
| English | `en` | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9 | 100 |
| Hindi | `hi` | ०, १, २, ३, ४, ५, ६, ७, ८, ९ | १००  |
| Marathi | `mr` | ०, १, २, ३, ४, ५, ६, ७, ८, ९ | १०० |
| Odia | `or` | ୦, ୧, ୨, ୩, ୪, ୫, ୬, ୭, ୮, ୯ | ୧୦୦ |
| Kannada | `kn` | ೦, ೧, ೨, ೩, ೪, ೫, ೬, ೭, ೮, ೯ | ೧೦೦ |
| Gujarati | `gu` | ૦, ૧, ૨, ૩, ૪, ૫, ૬, ૭, ૮, ૯ | ૧૦૦ |
| Tamil | `ta` | ௦, ௧, ௨, ௩, ௪, ௫, ௬, ௭, ०, ௯ | ௧०० |
| Telugu | `te` | ౦, ౧, ౨, ౩, ౪, ౫, ౬, ౭, ౮, ౯ | ౧౦౦ |
| Malayalam | `ml` | ൦, ൧, ൨, ൩, ൪, ൫, ൬, ൭, ൮, ൯ | ൧൦൦ |
| Bengali | `bn` | ০, १, २, ३, ৪, ৫, ৬, ৭, ৮, ৯ | १०० |
| Punjabi | `pa` | ੦, ੧, ੨, ੩, ੪, ੫, ੬, ੭, ੮, ੯ | ੧੦੦ |
| Urdu | `ur` | ۰, ۱, ۲, ۳, ۴, ۵, ۶, ۷, ۸, ۹ | १०० |

## Usage

### Automatic Global Conversion (Recommended)

The `NumericTranslationProvider` is already wrapped in `main.tsx`, so ALL numbers automatically convert:

```tsx
// No code changes needed! Just works automatically
<div>Price: ₹120/kg</div>  // → Price: ₹૧૨૦/kg (in Gujarati)
<div>Quantity: 500 kg</div> // → Quantity: ૫૦૦ kg (in Gujarati)
```

### Component-Level Wrapper (Optional)

For explicit control, use the `NumericDisplay` component:

```tsx
import NumericDisplay from '../components/common/NumericDisplay';

// Simple number
<NumericDisplay value={42} />  // → ૪૨ (in Gujarati)

// Currency (₹)
<NumericDisplay value={120} type="currency" />  // → ₹૧૨૦

// Percentage
<NumericDisplay value={5} type="percentage" />  // → ૫%

// Measurement (temperature, humidity)
<NumericDisplay value={12.5} type="measurement" unit="°C" />  // → ૧૨.૫°C

// Formatted number (with thousands separator)
<NumericDisplay value={1000000} type="formatted" />  // → ૧,००,००० (in Hindi)

// Decimal
<NumericDisplay value={3.14159} type="decimal" decimals={2} />  // → ૩.૧૪ (in Gujarati)
```

### Hook-Based Conversion

For dynamic content that changes after render:

```tsx
import { useNumericTranslation, useNumericTranslationDynamic } from '../hooks/useNumericTranslation';

// Static content - converted once on mount
export function MyComponent() {
  const ref = useNumericTranslation();
  return <div ref={ref}>Price: 120, Quantity: 500</div>;
}

// Dynamic content - re-converted when DOM changes
export function DynamicChart() {
  const ref = useNumericTranslationDynamic();
  return <div ref={ref}>{/* Chart with changing numbers */}</div>;
}
```

### Direct Conversion Functions

For programmatic conversion:

```tsx
import {
  convertNumerals,
  convertPercentage,
  convertCurrency,
  convertMeasurement,
  formatLocaleNumber,
  formatDecimal,
} from '../utils/numeralDisplay';

// Convert numerals
convertNumerals('12345', 'gu')  // → '૧૨૩૪૫'

// Convert percentage
convertPercentage('5%', 'hi')   // → '५%'

// Convert currency
convertCurrency(1200, 'kn')     // → '₹೧೨೦೦'

// Convert measurement
convertMeasurement(25.5, '°C', 'ta')  // → '२५.५°C'

// Format with thousands separator
formatLocaleNumber(1000000, 'bn')     // → '१०,००,०००'

// Format with decimals
formatDecimal(3.14159, 2, 'te')       // → '३.१४'
```

## Protected Elements

Certain elements should NOT be translated:

```tsx
// Elements with notranslate class are skipped
<div className="notranslate">Keep these numbers: 123</div>

// Or use translate="no" attribute
<div translate="no">Don't translate: 456</div>

// Or use data-notranslate
<div data-notranslate>789</div>
```

**Examples of protected elements:**
- Crate/batch codes (already converted with `convertToTargetScript()`)
- API keys or identifiers
- Brand names like "SystmII"
- Technical IDs

## Implementation Details

### Global CSS Utilities

The following CSS classes are available for styling numeric displays:

```css
.numeric-display          /* General numeric container */
.price-display            /* Price values */
.currency-display         /* Currency amounts */
.percentage-display       /* Percentages */
.quantity-display         /* Quantities/counts */
.measurement-display      /* Measurements (temp, humidity) */
.temperature-display      /* Temperature values */
.humidity-display         /* Humidity values */
.chart-value              /* Chart data values */
.metric-value             /* Large metric displays */
.indicator-numeric        /* Small numeric indicators */
table td.numeric          /* Table numeric cells */
```

### How It Works

1. **On language change** → `useLanguageStore` triggers update
2. **Provider re-runs** → `NumericTranslationProvider` activates
3. **DOM tree walk** → Finds all text nodes with numerals
4. **Numeral mapping** → Replaces each digit with target script
5. **MutationObserver** → Watches for new content, re-converts dynamically

### Performance

- **Minimal overhead**: Conversion is O(n) where n = number of digits
- **Smart filtering**: Only processes text with numerals
- **Memoized mappings**: Numeral arrays pre-computed
- **No flickering**: Conversion happens before render (in provider)
- **Scales well**: Even with thousands of numeric values

## Examples

### Market Intelligence Page

**Before:**
```
Current Price: ₹120/kg
Change: +5%
Quantity Sold: 1,500 kg
```

**After (Gujarati):**
```
Current Price: ₹૧૨૦/kg
Change: +૫%
Quantity Sold: ૧,૫૦૦ kg
```

### Inventory Page

**Before:**
```
Quantity in Stock: 2,500 kg
Temperature: 12.5°C
Humidity: 85%
Days Remaining: 7
```

**After (Odia):**
```
Quantity in Stock: २,୫०० kg
Temperature: १२.५°C
Humidity: ८५%
Days Remaining: ७
```

### Dashboard

**Before:**
```
Daily Revenue: ₹45,000
Conversion Rate: 92%
Active Orders: 15
Average Rating: 4.8
```

**After (Hindi):**
```
Daily Revenue: ₹४५,०००
Conversion Rate: ९२%
Active Orders: १५
Average Rating: ४.८
```

## Troubleshooting

### Numbers not translating?

1. **Check language setting**: Ensure language is not `en`
2. **Check parent**: Verify element doesn't have `notranslate` class
3. **Check content**: Make sure text actually contains numerals
4. **Check provider**: Verify `NumericTranslationProvider` wraps your component

### Unwanted translations?

Add `notranslate` class to protect elements:
```tsx
<div className="notranslate">Keep this: 123</div>
```

### Performance issues?

- Reduce dynamic content updates
- Use `useNumericTranslation` (one-time) instead of `useNumericTranslationDynamic` (continuous watch)
- For large tables, consider virtualizing with windowing

## Files Added

- `frontend/src/utils/numeralDisplay.ts` — Core conversion utilities
- `frontend/src/utils/numeralConverter.ts` — Character script conversion (crate/batch codes)
- `frontend/src/components/common/NumericDisplay.tsx` — Wrapper component
- `frontend/src/hooks/useNumericTranslation.ts` — React hooks
- `frontend/src/providers/NumericTranslationProvider.tsx` — Global provider
- `frontend/src/styles/globals.css` — Added CSS utilities
- `frontend/src/main.tsx` — Integrated provider

## Related Features

- **Crate Code Translation**: See `convertToTargetScript()` in `numeralConverter.ts`
- **UI Text Translation**: See `bhasha-config.ts` for hardcoded translations
- **Browser Translation**: See `browserTranslation.ts` for Google Translate widget

## Testing Checklist

- [ ] Switch language to Hindi → all numbers show Hindi numerals
- [ ] Switch to Gujarati → all numbers show Gujarati numerals
- [ ] Switch to Odia → all numbers show Odia numerals
- [ ] Dynamic content (chart updates) translates numerals in real-time
- [ ] `notranslate` class prevents translation
- [ ] Price display shows correct format (₹ + numerals)
- [ ] Percentage display shows correct format (numerals + %)
- [ ] Temperature/humidity display shows units correctly
- [ ] No console errors or performance issues
- [ ] All 12 languages work
