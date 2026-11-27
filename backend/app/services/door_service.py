import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
from app.database.supabase import supabase, get_previous_door_state
from app.config import DOOR_THRESHOLD_MINUTES

logger = logging.getLogger(__name__)


def process_door_state_change(door_id: str, new_state: int, room_id: Optional[str] = None) -> Optional[Dict]:
    """
    Process door state changes and create events when doors open/close.
    
    Args:
        door_id: ID of the door (door_sensor_1 or door_sensor_2 or room door ID)
        new_state: New door state (0 = Closed, 1 = Open)
        room_id: Optional room UUID
    """
    previous_state = get_previous_door_state(door_id)
    
    # Only create event when state actually changes
    if previous_state is not None and new_state == previous_state:
        return None
    
    # Door opened (0 -> 1)
    if new_state == 1:
        return create_door_open_event(door_id, room_id)
    
    # Door closed (1 -> 0)
    if new_state == 0:
        return close_door_open_event(door_id)
    
    return None


def create_door_open_event(door_id: str, room_id: Optional[str] = None) -> Dict:
    """
    Create a new door open event supporting both schema column variants.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    event_data = {
        "door_id": door_id,
        "room_id": room_id,
        "event_type": "open",
        "occurred_at": now_iso,
        "opened_at": now_iso,
        "closed_at": None,
        "duration_seconds": None,
        "duration_minutes": None,
        "created_at": now_iso
    }
    
    try:
        response = supabase.table("door_events").insert(event_data).execute()
        if response.data:
            return response.data[0]
    except Exception as e:
        logger.error("create_door_open_event error: %s", e)
    return event_data


def close_door_open_event(door_id: str) -> Optional[Dict]:
    """
    Close the most recent open door event by setting closed_at and duration.
    AUTO-CREATES ALERT if duration exceeds DOOR_THRESHOLD_MINUTES (Feature 2).
    """
    try:
        # Find the most recent open event for this door
        response = (
            supabase
            .table("door_events")
            .select("*")
            .eq("door_id", door_id)
            .is_("closed_at", None)
            .order("opened_at", desc=True)
            .limit(1)
            .execute()
        )
        
        if not response.data:
            return None
        
        event = response.data[0]
        open_time_str = event.get("opened_at") or event.get("occurred_at")
        opened_at = datetime.fromisoformat(open_time_str.replace("Z", "+00:00")) if open_time_str else datetime.now(timezone.utc)
        closed_at = datetime.now(timezone.utc)
        
        duration_seconds = (closed_at - opened_at).total_seconds()
        duration_minutes = duration_seconds / 60
        
        update_data = {
            "closed_at": closed_at.isoformat(),
            "duration_seconds": round(duration_seconds, 2),
            "duration_minutes": round(duration_minutes, 2)
        }
        
        resp = supabase.table("door_events").update(update_data).eq("id", event["id"]).execute()
        updated_event = resp.data[0] if resp.data else None
        
        # ─── FEATURE 2: AUTO DOOR ALERTS ──────────────────────────────────────
        # Create alert if door was open too long (non-blocking, exceptions caught)
        if updated_event:
            try:
                if duration_minutes > DOOR_THRESHOLD_MINUTES:
                    _create_door_duration_alert(door_id, duration_minutes, event.get("room_id"))
            except Exception as alert_error:
                logger.warning("Failed to create door alert: %s", alert_error)
        
        return updated_event
    except Exception as e:
        logger.error("close_door_open_event error: %s", e)
        return None


def _create_door_duration_alert(door_id: str, duration_minutes: float, room_id: Optional[str] = None) -> Optional[str]:
    """
    Create alert when door remains open beyond threshold (Feature 2).
    
    SAFETY:
    - Non-blocking: Exceptions caught and logged
    - Graceful: Returns None on failure, doesn't crash door processing
    - Idempotent: Multiple close events create separate alerts (expected behavior)
    """
    try:
        now_iso = datetime.now(timezone.utc).isoformat()
        
        alert_data = {
            "room_id": room_id,
            "alert_type": "door_duration_exceeded",
            "severity": "warning",
            "title": f"Door open too long ({duration_minutes:.1f} min)",
            "description": f"Door {door_id} was open for {duration_minutes:.1f} minutes, exceeding {DOOR_THRESHOLD_MINUTES} min threshold",
            "sensor_type": "door_sensor",
            "sensor_number": 1,
            "current_value": duration_minutes,
            "min_value": None,
            "max_value": DOOR_THRESHOLD_MINUTES,
            "status": "active",
            "acknowledged": False,
            "created_at": now_iso,
            "triggered_by": door_id
        }
        
        response = supabase.table("sensor_alerts").insert(alert_data).execute()
        if response.data:
            alert_id = response.data[0].get("id")
            logger.info("Created door duration alert %s: %s min > %s min", alert_id, duration_minutes, DOOR_THRESHOLD_MINUTES)
            
            # Track in door_daily_stats
            _update_door_daily_stats(door_id, room_id, "alert_count")
            
            return alert_id
    except Exception as e:
        logger.error("_create_door_duration_alert error: %s", e)
    
    return None


def _update_door_daily_stats(door_id: str, room_id: Optional[str], stat_field: str) -> bool:
    """
    Track door metrics in door_daily_stats table (Feature 2).
    Increments counter or records event for analytics.
    """
    try:
        today = datetime.now(timezone.utc).date().isoformat()
        
        # Try to find existing stats for today
        response = supabase.table("door_daily_stats").select("*").eq("date", today).eq("door_id", door_id).execute()
        
        if response.data:
            # Update existing record
            existing = response.data[0]
            current_count = existing.get(stat_field, 0) or 0
            update_payload = {stat_field: current_count + 1}
            supabase.table("door_daily_stats").update(update_payload).eq("id", existing["id"]).execute()
        else:
            # Create new daily record
            insert_payload = {
                "date": today,
                "door_id": door_id,
                "room_id": room_id,
                "open_count": 0,
                "total_open_minutes": 0,
                "alert_count": 0,
                stat_field: 1
            }
            supabase.table("door_daily_stats").insert(insert_payload).execute()
        
        return True
    except Exception as e:
        logger.warning("_update_door_daily_stats error: %s", e)
        return False


def get_door_frequency_today(door_id: str) -> int:
    """
    Get the number of times a door was opened today.
    
    Args:
        door_id: ID of the door
    
    Returns:
        Count of door open events today
    """
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time()).isoformat()
    today_end = datetime.combine(today, datetime.max.time()).isoformat()
    
    response = (
        supabase
        .table("door_events")
        .select("*")
        .eq("door_id", door_id)
        .gte("opened_at", today_start)
        .lte("opened_at", today_end)
        .execute()
    )
    
    return len(response.data) if response.data else 0


def get_door_open_duration_today(door_id: str) -> float:
    """
    Get total door open duration in minutes for today.
    
    Args:
        door_id: ID of the door
    
    Returns:
        Total duration in minutes
    """
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time()).isoformat()
    today_end = datetime.combine(today, datetime.max.time()).isoformat()
    
    response = (
        supabase
        .table("door_events")
        .select("duration_minutes")
        .eq("door_id", door_id)
        .gte("opened_at", today_start)
        .lte("opened_at", today_end)
        .not_("duration_minutes", "null")
        .execute()
    )
    
    if not response.data:
        return 0.0
    
    total_duration = sum(event["duration_minutes"] or 0 for event in response.data)
    return round(total_duration, 2)


def get_total_door_frequency_today() -> Dict[str, int]:
    """
    Get door open frequency for both doors today.
    
    Returns:
        Dict with door_1_frequency and door_2_frequency
    """
    return {
        "door_1_frequency": get_door_frequency_today("door_sensor_1"),
        "door_2_frequency": get_door_frequency_today("door_sensor_2")
    }


def get_total_door_duration_today() -> Dict[str, float]:
    """
    Get total door open duration for both doors today.
    
    Returns:
        Dict with door_1_duration and door_2_duration in minutes
    """
    return {
        "door_1_duration": get_door_open_duration_today("door_sensor_1"),
        "door_2_duration": get_door_open_duration_today("door_sensor_2")
    }


def check_door_threshold() -> bool:
    """
    Check if total door open duration today exceeds the threshold.
    
    Returns:
        True if threshold exceeded, False otherwise
    """
    durations = get_total_door_duration_today()
    total_duration = durations["door_1_duration"] + durations["door_2_duration"]
    
    return total_duration > DOOR_THRESHOLD_MINUTES


def get_remaining_allowed_duration() -> float:
    """
    Calculate remaining allowed door open duration for today.
    
    Returns:
        Remaining duration in minutes (can be negative if exceeded)
    """
    durations = get_total_door_duration_today()
    total_duration = durations["door_1_duration"] + durations["door_2_duration"]
    
    remaining = DOOR_THRESHOLD_MINUTES - total_duration
    return round(remaining, 2)


def get_door_status() -> Dict:
    """
    Get comprehensive door status including current states, frequency, duration, and alerts.
    Updated to use OR logic: any sensor=1 means closed, both=0 means open.
    
    Returns:
        Dict with door_1_state, door_2_state, final_status, frequency, duration, remaining_duration, and alert
    """
    # Get latest sensor readings for door states
    response = (
        supabase
        .table("sensor_readings")
        .select("door_sensor1", "door_sensor2")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    
    door_1_state = 0
    door_2_state = 0
    
    if response.data:
        door_1_state = response.data[0].get("door_sensor1", 0)
        door_2_state = response.data[0].get("door_sensor2", 0)
    
    # Apply OR logic: any sensor=1 means closed, both=0 means open
    # Note: Sensor values are inverted for physical door sensors
    # 1 = sensor active (door closed), 0 = sensor inactive (door open)
    final_status = "closed" if (door_1_state == 1 or door_2_state == 1) else "open"
    
    frequency = get_total_door_frequency_today()
    duration = get_total_door_duration_today()
    total_duration = duration["door_1_duration"] + duration["door_2_duration"]
    remaining_duration = get_remaining_allowed_duration()
    alert = check_door_threshold()
    
    return {
        "door_1_state": door_1_state,
        "door_2_state": door_2_state,
        "final_status": final_status,
        "door_1_frequency": frequency["door_1_frequency"],
        "door_2_frequency": frequency["door_2_frequency"],
        "door_1_duration": duration["door_1_duration"],
        "door_2_duration": duration["door_2_duration"],
        "total_duration": total_duration,
        "remaining_allowed_duration": remaining_duration,
        "door_alert": alert,
        "threshold_minutes": DOOR_THRESHOLD_MINUTES
    }


def get_door_events_today(limit: int = 50) -> List[Dict]:
    """
    Get door events for today with optional limit.
    
    Args:
        limit: Maximum number of events to return
    
    Returns:
        List of door event dicts
    """
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time()).isoformat()
    today_end = datetime.combine(today, datetime.max.time()).isoformat()
    
    response = (
        supabase
        .table("door_events")
        .select("*")
        .gte("opened_at", today_start)
        .lte("opened_at", today_end)
        .order("opened_at", desc=True)
        .limit(limit)
        .execute()
    )
    
    return response.data if response.data else []
