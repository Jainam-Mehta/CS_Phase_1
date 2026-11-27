/**
 * Hook for automatic numeric translation in DOM elements
 * Usage: const ref = useNumericTranslation() and attach to element that contains numbers
 */

import { useEffect, useRef } from 'react';
import { convertNumerals } from '../utils/numeralDisplay';
import { useLanguageStore } from '../stores/useLanguageStore';

/**
 * Hook that automatically converts all numerals in an element to target language script
 * @returns React ref to attach to the element
 */
export function useNumericTranslation() {
  const ref = useRef<HTMLElement>(null);
  const { language } = useLanguageStore();

  useEffect(() => {
    if (!ref.current || language === 'en') return;

    const element = ref.current;
    
    /**
     * Walk through all text nodes and convert numerals
     */
    const walkNodes = (node: Node) => {
      if (node.nodeType === Node.TEXT_NODE) {
        const text = node.textContent || '';
        // Check if text contains any numerals
        if (/\d/.test(text)) {
          const converted = convertNumerals(text, language as any);
          node.textContent = converted;
        }
      } else if (node.nodeType === Node.ELEMENT_NODE) {
        // Skip elements marked with notranslate
        const elem = node as HTMLElement;
        if (elem.classList && elem.classList.contains('notranslate')) {
          return;
        }
        
        // Process child nodes
        for (const child of Array.from(node.childNodes)) {
          walkNodes(child);
        }
      }
    };

    walkNodes(element);
  }, [language]);

  return ref;
}

/**
 * Alternative approach: Use MutationObserver to handle dynamically added content
 */
export function useNumericTranslationDynamic() {
  const ref = useRef<HTMLElement>(null);
  const { language } = useLanguageStore();

  useEffect(() => {
    if (!ref.current || language === 'en') return;

    const element = ref.current;
    const observer = new MutationObserver(() => {
      // On any DOM change, re-convert numerals in the element
      const walkNodes = (node: Node) => {
        if (node.nodeType === Node.TEXT_NODE) {
          const text = node.textContent || '';
          if (/\d/.test(text)) {
            // Only convert if not already converted (simple check)
            const converted = convertNumerals(text, language as any);
            if (node.textContent !== converted) {
              node.textContent = converted;
            }
          }
        } else if (node.nodeType === Node.ELEMENT_NODE) {
          const elem = node as HTMLElement;
          if (elem.classList && elem.classList.contains('notranslate')) {
            return;
          }
          for (const child of Array.from(node.childNodes)) {
            walkNodes(child);
          }
        }
      };

      walkNodes(element);
    });

    // Watch for text changes and DOM additions
    observer.observe(element, {
      childList: true,
      subtree: true,
      characterData: true,
    });

    return () => observer.disconnect();
  }, [language]);

  return ref;
}
