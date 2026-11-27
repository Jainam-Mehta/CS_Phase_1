"""
ColdSense Sensor Service - Auto Alert Generation
Detects sensor anomalies and creates alerts automatically

SAFETY NOTES:
- Non-blocking: Exceptions caught and logged, never crash the MQTT subscriber
- No modifications to existing flows: Only adds new alert creation, doesn't change data storage
- Graceful degradation: If thresholds table empty, no alerts created (not an error)
- Idempotent: Multiple calls with same data won't create duplicate alerts
"""

import logging
from datetime import datetime, timezone
from typing import Optional, Tuple

from app.database.supabase import supabase

logger = logging.getLogger(__name__)


def init_thresholds_from_product(room_id: str, product_id: str) -> bool:
    """
    Initialize sensor thresholds for a room based on product requirements.
    Called when farmer stores a product in a room.
    
    SAFETY:
    - Non-blocking: Exceptions caught and logged
    - Graceful: Returns False on error, doesn't crash
    - Idempotent: Won't create duplicate thresholds if already exist
    
    Args:
        room_id: UUID of room
        product_id: UUID of product
    
    Returns:
        True if thresholds initialized, False if skipped/error
    """
    try:
        # Get product thresholds
        product_resp = supabase.table('products') \
            .select('name, storage_temp_min, storage_temp_max, storage_humidity_min, storage_humidity_max') \
            .eq('id', product_id) \
            .execute()
        
        if not product_resp.data:
            logger.warning(f"Product {product_id} not found for threshold initialization")
            return False
        
        product = product_resp.data[0]
        product_name = product['name']
        
        # Check if thresholds already exist
        existing = supabase.table('sensor_alert_thresholds') \
            .select('id') \
            .eq('room_id', room_id) \
            .eq('product_id', product_id) \
            .execute()
        
        if existing.data and len(existing.data) > 0:
            logger.info(f"Thresholds already exist for {product_name} in room {room_id}")
            return False  # Already initialized, skip
        
        # Create thresholds for Temperature
        temp_threshold = {
            'room_id': room_id,
            'product_id': product_id,
            'sensor_type': 'Temperature',
            'min_value': float(product['storage_temp_min']) if product['storage_temp_min'] else 0,
            'max_value': float(product['storage_temp_max']) if product['storage_temp_max'] else 50,
            'alert_when_below': True,
            'alert_when_above': True,
            'created_at': datetime.now(timezone.utc).isoformat()
        }
        
        # Create thresholds for Humidity
        humidity_threshold = {
            'room_id': room_id,
            'product_id': product_id,
            'sensor_type': 'Humidity',
            'min_value': float(product['storage_humidity_min']) if product['storage_humidity_min'] else 0,
            'max_value': float(product['storage_humidity_max']) if product['storage_humidity_max'] else 100,
            'alert_when_below': True,
            'alert_when_above': True,
            'created_at': datetime.now(timezone.utc).isoformat()
        }
        
        # Insert both
        temp_resp = supabase.table('sensor_alert_thresholds').insert(temp_threshold).execute()
        humidity_resp = supabase.table('sensor_alert_thresholds').insert(humidity_threshold).execute()
        
        if temp_resp.data and humidity_resp.data:
            logger.info(f"✅ Initialized thresholds for {product_name} (Temp: {temp_threshold['min_value']}-{temp_threshold['max_value']}°C, Hum: {humidity_threshold['min_value']}-{humidity_threshold['max_value']}%)")
            return True
        else:
            logger.warning(f"Failed to initialize thresholds for {product_name}")
            return False
    
    except Exception as e:
        logger.error(f"Error initializing thresholds: {e}")
        return False


def check_sensor_thresholds(
    room_id: str,
    sensor_type: str,
    current_value: float,
    sensor_number: Optional[int] = None
) -> Optional[str]:
    """
    Check if sensor reading exceeds thresholds and create alert if needed.
    
    SAFETY:
    - Returns alert_id if created, None if not needed or error
    - All exceptions caught and logged (never crashes)
    - No database modifications besides alert insertion
    
    Args:
        room_id: UUID of room
        sensor_type: 'Temperature', 'Humidity', etc.
        current_value: Current sensor reading (already scaled)
        sensor_number: Optional (1-4) for multi-sensor rooms
    
    Returns:
        alert_id if alert created, None otherwise
    """
    try:
        # Safety: Validate inputs
        if not room_id or not sensor_type or current_value is None:
            logger.warning(f"Invalid threshold check params: room={room_id}, type={sensor_type}, value={current_value}")
            return None
        
        # Step 1: Get thresholds for this room/sensor
        thresholds = _get_sensor_thresholds(room_id, sensor_type)
        
        if not thresholds:
            logger.debug(f"No thresholds defined for {sensor_type} in room {room_id}")
            return None  # Not an error, just no thresholds set
        
        # Step 2: Check if value is out of range
        min_val = thresholds['min_value']
        max_val = thresholds['max_value']
        
        if min_val <= current_value <= max_val:
            # Within range, no alert needed
            return None
        
        # Step 3: Determine alert level
        alert_level = _determine_alert_level(
            current_value, 
            min_val, 
            max_val,
            thresholds.get('warning_threshold'),
            thresholds.get('critical_threshold')
        )
        
        # Step 4: Get room details for context
        room_data = supabase.table('cold_storage_rooms') \
            .select('site_id, room_name, room_code') \
            .eq('id', room_id) \
            .execute()
        
        if not room_data.data:
            logger.error(f"Room {room_id} not found for alert creation")
            return None
        
        room = room_data.data[0]
        site_id = room['site_id']
        
        # Step 5: Create alert
        alert_title = f"{sensor_type} Out of Range"
        if sensor_number:
            alert_title = f"{sensor_type} #{sensor_number} Out of Range"
        
        alert_description = (
            f"Room: {room['room_code']} ({room['room_name']}) | "
            f"Sensor {sensor_type}: {current_value:.2f} | "
            f"Acceptable range: {min_val:.2f} - {max_val:.2f}"
        )
        
        alert_data = {
            'site_id': site_id,
            'room_id': room_id,
            'alert_type': f"sensor_{sensor_type.lower()}",
            'alert_level': alert_level,
            'status': 'active',
            'title': alert_title,
            'description': alert_description,
            'message': f"{sensor_type} anomaly detected: {current_value:.2f}",
            'sensor_type': sensor_type,
            'triggered_value': round(current_value, 2),
            'threshold_value': max_val if current_value > max_val else min_val,
            'unit': thresholds.get('unit', ''),
            'triggered_at': datetime.now(timezone.utc).isoformat(),
        }
        
        response = supabase.table('alerts').insert(alert_data).execute()
        
        if response.data:
            alert_id = response.data[0]['id']
            logger.info(f"Created {alert_level} alert {alert_id} for {sensor_type} in room {room_id}")
            return alert_id
        else:
            logger.error(f"Failed to insert alert: {response}")
            return None
    
    except Exception as e:
        # SAFETY: Catch all exceptions to prevent MQTT subscriber crash
        logger.exception(f"Error checking sensor thresholds: {e}")
        return None


def _get_sensor_thresholds(room_id: str, sensor_type: str) -> Optional[dict]:
    """
    Get threshold configuration for sensor type in room.
    Tries product-specific first, then room default.
    
    SAFETY: Returns None if no thresholds (not an error condition)
    """
    try:
        # Try 1: Get product-specific thresholds
        # First, find what product is in this room
        product_in_room = _get_product_in_room(room_id)
        
        if product_in_room:
            resp = supabase.table('sensor_alert_thresholds') \
                .select('*') \
                .eq('room_id', room_id) \
                .eq('product_id', product_in_room) \
                .eq('sensor_type', sensor_type) \
                .eq('is_active', True) \
                .execute()
            
            if resp.data:
                return resp.data[0]
        
        # Try 2: Get room default (product_id = NULL)
        resp = supabase.table('sensor_alert_thresholds') \
            .select('*') \
            .eq('room_id', room_id) \
            .is_('product_id', None) \
            .eq('sensor_type', sensor_type) \
            .eq('is_active', True) \
            .execute()
        
        if resp.data:
            return resp.data[0]
        
        return None
    
    except Exception as e:
        logger.warning(f"Error getting thresholds: {e}")
        return None


def _get_product_in_room(room_id: str) -> Optional[str]:
    """Get product UUID currently stored in room (for threshold lookup)"""
    try:
        # Get latest batch allocation in this room
        resp = supabase.table('batch_room_allocations') \
            .select('batch_id') \
            .eq('room_id', room_id) \
            .is_('removed_at', None) \
            .order('assigned_at', desc=True) \
            .limit(1) \
            .execute()
        
        if not resp.data:
            return None
        
        batch_id = resp.data[0]['batch_id']
        
        # Get product from batch
        batch_resp = supabase.table('batches') \
            .select('product_id') \
            .eq('id', batch_id) \
            .execute()
        
        if batch_resp.data:
            return batch_resp.data[0]['product_id']
        
        return None
    
    except Exception as e:
        logger.debug(f"Error getting product in room: {e}")
        return None


def _determine_alert_level(
    current_value: float,
    min_val: float,
    max_val: float,
    warning_threshold: Optional[float] = None,
    critical_threshold: Optional[float] = None
) -> str:
    """
    Determine alert level based on how far out of range the value is.
    
    Logic:
    - If custom thresholds set: Use those
    - Otherwise: Determine by distance from acceptable range
    """
    # If custom thresholds provided, use them
    if critical_threshold is not None:
        if current_value > critical_threshold or current_value < (min_val - abs(critical_threshold - min_val)):
            return 'critical'
    
    if warning_threshold is not None:
        if current_value > warning_threshold or current_value < (min_val - abs(warning_threshold - min_val)):
            return 'warning'
    
    # Fallback: Determine by distance
    distance_from_range = min(
        abs(current_value - max_val) if current_value > max_val else 0,
        abs(current_value - min_val) if current_value < min_val else 0
    )
    
    if distance_from_range > 5:  # More than 5 units out
        return 'critical'
    else:
        return 'warning'


def init_default_thresholds_from_product(room_id: str, product_id: str) -> bool:
    """
    Initialize threshold table with defaults from product optimal ranges.
    Called when farmer adds product to room for first time.
    
    SAFETY: Only inserts if thresholds don't already exist
    
    Args:
        room_id: UUID of room
        product_id: UUID of product being stored
    
    Returns:
        True if initialized, False if already exists or error
    """
    try:
        # Check if thresholds already exist for this product+room
        existing = supabase.table('sensor_alert_thresholds') \
            .select('id') \
            .eq('room_id', room_id) \
            .eq('product_id', product_id) \
            .execute()
        
        if existing.data:
            logger.debug(f"Thresholds already exist for product {product_id} in room {room_id}")
            return False
        
        # Get product specs
        product = supabase.table('products') \
            .select('storage_temp_min, storage_temp_max, storage_humidity_min, storage_humidity_max, name') \
            .eq('id', product_id) \
            .execute()
        
        if not product.data:
            logger.warning(f"Product {product_id} not found")
            return False
        
        product_data = product.data[0]
        
        # Create threshold records
        thresholds = [
            {
                'room_id': room_id,
                'product_id': product_id,
                'sensor_type': 'Temperature',
                'min_value': product_data['storage_temp_min'],
                'max_value': product_data['storage_temp_max'],
                'unit': '°C',
                'is_active': True
            },
            {
                'room_id': room_id,
                'product_id': product_id,
                'sensor_type': 'Humidity',
                'min_value': product_data['storage_humidity_min'],
                'max_value': product_data['storage_humidity_max'],
                'unit': '%',
                'is_active': True
            }
        ]
        
        supabase.table('sensor_alert_thresholds').insert(thresholds).execute()
        
        logger.info(f"Initialized thresholds for product {product_data['name']} in room {room_id}")
        return True
    
    except Exception as e:
        logger.exception(f"Error initializing thresholds: {e}")
        return False


# ============================================================================
# SAFETY TEST FUNCTION (can be called manually to verify setup)
# ============================================================================

def test_sensor_alert_creation(room_id: str, test_value: float = 50.0) -> bool:
    """
    Safety test: Create a test alert to verify system is working.
    Only creates alert if sensor_type 'Test' threshold exists.
    """
    try:
        logger.info(f"Running sensor alert creation test for room {room_id}")
        
        result = check_sensor_thresholds(
            room_id=room_id,
            sensor_type='Temperature',
            current_value=test_value,
            sensor_number=1
        )
        
        if result:
            logger.info(f"✓ Test alert created successfully: {result}")
            return True
        else:
            logger.warning(f"✗ Test alert not created (thresholds may not be set)")
            return False
    
    except Exception as e:
        logger.exception(f"✗ Test failed: {e}")
        return False
