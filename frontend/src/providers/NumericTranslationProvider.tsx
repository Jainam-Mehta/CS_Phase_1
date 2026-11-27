import React, { useEffect } from 'react';
import { useLanguageStore } from '../stores/useLanguageStore';
import { convertNumerals, NUMERAL_MAPS } from '../utils/numeralDisplay';
import type { LanguageCode } from '../utils/numeralConverter';

interface NumericTranslationProviderProps {
  children: React.ReactNode;
}

/**
 * Accurately translate numerals in text nodes without disrupting Google Translate font nodes or formatting
 */
function translateTextNode(node: Text, language: LanguageCode) {
  const parent = node.parentElement;
  if (!parent) return;

  // Skip elements that should never be translated or modified
  if (
    parent.closest('.notranslate') ||
    parent.closest('[translate="no"]') ||
    parent.closest('script') ||
    parent.closest('style') ||
    parent.closest('input') ||
    parent.closest('textarea') ||
    parent.closest('select') ||
    parent.isContentEditable
  ) {
    return;
  }

  const text = node.nodeValue;
  if (!text || !/[0-9]/.test(text)) return;

  // Save original un-translated ASCII value to prevent compounding distortion
  let original = (node as any).__orig_text;
  if (!original) {
    (node as any).__orig_text = text;
    original = text;
  }

  const converted = convertNumerals(original, language);
  if (node.nodeValue !== converted) {
    node.nodeValue = converted;
  }
}

function walkAndTranslate(root: Node, language: LanguageCode) {
  if (language === 'en') return;

  const walker = document.createTreeWalker(
    root,
    NodeFilter.SHOW_TEXT,
    {
      acceptNode(node: Node) {
        const text = node.nodeValue;
        if (!text || !/[0-9]/.test(text)) {
          return NodeFilter.FILTER_SKIP;
        }
        const parent = (node as Text).parentElement;
        if (!parent || parent.closest('.notranslate') || parent.closest('[translate="no"]')) {
          return NodeFilter.FILTER_REJECT;
        }
        return NodeFilter.FILTER_ACCEPT;
      }
    }
  );

  const textNodes: Text[] = [];
  while (walker.nextNode()) {
    textNodes.push(walker.currentNode as Text);
  }

  for (const tn of textNodes) {
    translateTextNode(tn, language);
  }
}

export const NumericTranslationProvider: React.FC<NumericTranslationProviderProps> = ({ children }) => {
  // DISABLED: Using component-based numeric conversion instead (NumericDisplay.tsx)
  // This provider has been replaced with render-time conversion to fix React reconciliation issues
  return <>{children}</>;
};

export default NumericTranslationProvider;
