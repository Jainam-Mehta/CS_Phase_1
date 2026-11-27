"""
Google Translate API Service with Redis Caching

This service provides translation functionality with built-in caching to minimize API calls.
Caching strategy:
- Backend Redis cache: 30 days (avoid repeated API calls)
- Frontend localStorage: 30 days (avoid repeated backend calls)
"""

import json
import logging
import os
from typing import Optional
from datetime import datetime, timedelta
import hashlib

try:
    from google.cloud import translate_v2
    GOOGLE_TRANSLATE_AVAILABLE = True
except ImportError:
    GOOGLE_TRANSLATE_AVAILABLE = False

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logger = logging.getLogger(__name__)

# Redis cache configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))
CACHE_TTL = 30 * 24 * 60 * 60  # 30 days in seconds

# Google Translate configuration
GOOGLE_PROJECT_ID = os.getenv("GOOGLE_PROJECT_ID")
GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

# Initialize Redis connection (optional, graceful degradation)
redis_client = None
if REDIS_AVAILABLE:
    try:
        redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_DB,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_keepalive=True
        )
        redis_client.ping()
        logger.info("✅ Redis cache connected")
    except Exception as e:
        logger.warning(f"⚠️ Redis cache unavailable: {e} - will operate without caching")
        redis_client = None

# Initialize Google Translate client
translate_client = None
if GOOGLE_TRANSLATE_AVAILABLE and GOOGLE_PROJECT_ID:
    try:
        translate_client = translate_v2.Client(project_id=GOOGLE_PROJECT_ID)
        logger.info("✅ Google Translate API client initialized")
    except Exception as e:
        logger.error(f"❌ Failed to initialize Google Translate: {e}")
        GOOGLE_TRANSLATE_AVAILABLE = False


def _get_cache_key(text: str, target_language: str) -> str:
    """Generate cache key for translation."""
    combined = f"{text}:{target_language}"
    return f"translate:{hashlib.md5(combined.encode()).hexdigest()}"


def _get_from_cache(text: str, target_language: str) -> Optional[str]:
    """Retrieve translation from cache."""
    if not redis_client:
        return None
    
    try:
        cache_key = _get_cache_key(text, target_language)
        cached_value = redis_client.get(cache_key)
        if cached_value:
            logger.debug(f"Cache HIT for: {text[:50]}... → {target_language}")
            return cached_value
        logger.debug(f"Cache MISS for: {text[:50]}... → {target_language}")
        return None
    except Exception as e:
        logger.warning(f"⚠️ Cache retrieval failed: {e}")
        return None


def _set_in_cache(text: str, target_language: str, translation: str) -> None:
    """Store translation in cache."""
    if not redis_client:
        return
    
    try:
        cache_key = _get_cache_key(text, target_language)
        redis_client.setex(cache_key, CACHE_TTL, translation)
        logger.debug(f"Cached translation for: {text[:50]}... → {target_language}")
    except Exception as e:
        logger.warning(f"⚠️ Cache storage failed: {e}")


async def translate_text(
    text: str,
    target_language: str,
    source_language: str = "en"
) -> dict:
    """
    Translate text to target language using Google Translate API.
    
    Args:
        text: Text to translate
        target_language: Target language code (e.g., 'hi', 'ta', 'te')
        source_language: Source language code (default: 'en')
    
    Returns:
        dict with keys:
            - original_text: Original text
            - translated_text: Translated text (or original if translation failed)
            - target_language: Target language code
            - source_language: Source language code
            - cached: Boolean indicating if result came from cache
            - timestamp: ISO format timestamp
    
    Raises:
        ValueError: If text is empty or target_language is not provided
    """
    
    if not text or not text.strip():
        raise ValueError("Text cannot be empty")
    
    if not target_language:
        raise ValueError("Target language is required")
    
    # Normalize language codes to lowercase
    target_language = target_language.lower()
    source_language = source_language.lower()
    
    # English → English is a no-op (avoid API call)
    if source_language == target_language or target_language == "en":
        return {
            "original_text": text,
            "translated_text": text,
            "target_language": target_language,
            "source_language": source_language,
            "cached": False,
            "timestamp": datetime.utcnow().isoformat(),
            "note": "Source and target languages match - no translation needed"
        }
    
    # Try cache first
    cached_translation = _get_from_cache(text, target_language)
    if cached_translation:
        return {
            "original_text": text,
            "translated_text": cached_translation,
            "target_language": target_language,
            "source_language": source_language,
            "cached": True,
            "timestamp": datetime.utcnow().isoformat(),
        }
    
    # If Google Translate not available, return original text
    if not GOOGLE_TRANSLATE_AVAILABLE or not translate_client:
        logger.warning(f"⚠️ Google Translate not configured - returning original text")
        return {
            "original_text": text,
            "translated_text": text,
            "target_language": target_language,
            "source_language": source_language,
            "cached": False,
            "timestamp": datetime.utcnow().isoformat(),
            "note": "Google Translate API not configured - returning original text"
        }
    
    try:
        # Call Google Translate API
        result = translate_client.translate_text(
            text,
            target_language=target_language,
            source_language=source_language
        )
        
        translated_text = result.get("translatedText", text)
        
        # Store in cache
        _set_in_cache(text, target_language, translated_text)
        
        logger.info(f"✅ Translated: {text[:50]}... → {target_language}")
        
        return {
            "original_text": text,
            "translated_text": translated_text,
            "target_language": target_language,
            "source_language": source_language,
            "cached": False,
            "timestamp": datetime.utcnow().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"❌ Translation failed: {e}")
        # Graceful degradation: return original text
        return {
            "original_text": text,
            "translated_text": text,
            "target_language": target_language,
            "source_language": source_language,
            "cached": False,
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e)
        }


async def translate_batch(
    texts: list,
    target_language: str,
    source_language: str = "en"
) -> dict:
    """
    Translate multiple texts to target language.
    
    Args:
        texts: List of texts to translate
        target_language: Target language code
        source_language: Source language code (default: 'en')
    
    Returns:
        dict with:
            - translations: List of translation results
            - target_language: Target language
            - statistics: Cache hits/misses stats
    """
    
    if not texts:
        raise ValueError("Texts list cannot be empty")
    
    translations = []
    cache_hits = 0
    cache_misses = 0
    
    for text in texts:
        result = await translate_text(
            text,
            target_language=target_language,
            source_language=source_language
        )
        translations.append(result)
        
        if result.get("cached"):
            cache_hits += 1
        else:
            cache_misses += 1
    
    return {
        "translations": translations,
        "target_language": target_language,
        "source_language": source_language,
        "statistics": {
            "total": len(texts),
            "cache_hits": cache_hits,
            "cache_misses": cache_misses,
            "cache_hit_rate": f"{(cache_hits / len(texts) * 100):.1f}%" if texts else "0%"
        }
    }


def clear_cache(text: Optional[str] = None, target_language: Optional[str] = None) -> dict:
    """
    Clear translation cache.
    
    If both text and target_language provided: clears specific translation
    If only target_language provided: clears all translations for that language
    If nothing provided: clears entire cache (use with caution)
    
    Returns:
        dict with count of cleared items
    """
    
    if not redis_client:
        return {"message": "Redis cache not available", "cleared": 0}
    
    try:
        if text and target_language:
            # Clear specific translation
            cache_key = _get_cache_key(text, target_language)
            deleted = redis_client.delete(cache_key)
            return {"message": "Specific translation cleared", "cleared": deleted}
        
        elif target_language:
            # Clear all translations for a language
            pattern = f"translate:*{target_language}*"
            keys = redis_client.keys(pattern)
            if keys:
                deleted = redis_client.delete(*keys)
                return {"message": f"All translations for {target_language} cleared", "cleared": deleted}
            return {"message": "No translations found for that language", "cleared": 0}
        
        else:
            # Clear entire cache (dangerous!)
            redis_client.flushdb()
            return {"message": "⚠️ Entire cache cleared", "cleared": -1}
            
    except Exception as e:
        logger.error(f"❌ Cache clear failed: {e}")
        return {"error": str(e), "cleared": 0}


def get_cache_stats() -> dict:
    """Get translation cache statistics."""
    
    if not redis_client:
        return {"message": "Redis cache not available"}
    
    try:
        keys = redis_client.keys("translate:*")
        dbsize = redis_client.dbsize()
        
        return {
            "cache_enabled": True,
            "total_entries": len(keys),
            "total_db_size": dbsize,
            "cache_ttl_seconds": CACHE_TTL,
            "redis_host": REDIS_HOST,
            "redis_port": REDIS_PORT
        }
    except Exception as e:
        logger.error(f"❌ Cache stats failed: {e}")
        return {"error": str(e)}
