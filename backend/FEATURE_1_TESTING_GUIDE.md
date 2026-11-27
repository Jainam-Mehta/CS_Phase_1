# Feature 1: Auto Sensor Alerts - Testing & Verification Guide

**Status**: Ready for testing ✅
**Last Updated**: November 20, 2026

---

## Pre-Deployment Checklist

- [ ] Syntax verified (both files compile)
- [ ] No breaking changes to subscriber.py
- [ ] sensor_service.py handles all exceptions
- [ ] Database tables exist (door_daily_stats, sensor_alert_thresholds, product_compatibility_matrix)
- [ ] schema.txt updated with new tables
- [ ] Code review completed
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Deployed to dev environment
- [ ] Tested with live MQTT data
- [ ] Farmer + Owner tested end-to-end
- [ ] Production ready ✅

---

## Unit Tests

### Test 1: Sensor Service Import

**Goal**: Verify sensor_service.py can be imported without errors

```python
# File: backend/test_sensor_service.py
import pytest
from app.services.sensor_service import (
    check_sensor_thresholds,
    init_default_thresholds_from_product,
    test_sensor_alert_creation
)

def test_import():
    """Verify sensor_service imports correctly"""
    assert check_sensor_thresholds is not None
    assert init_default_thresholds_from_product is not None
    print("✓ Sensor service imports successfully")
```

**Run**:
```bash
cd backend
python -m pytest test_sensor_service.py::test_import -v
```

---

### Test 2: Threshold Lookup (No Alert)

**Goal**: Verify no alert created when value is in range

```python
def test_sensor_in_range():
    """Alert should NOT create if value in range"""
    # Setup: Insert threshold
    threshold = {
        'room_id': 'test-room-1',
        'sensor_type': 'Temperature',
        'min_value': 0.0,
        'max_value': 5.0,
        'unit': '°C',
        'is_active': True
    }
    supabase.table('sensor_alert_thresholds').insert(threshold).execute()
    
    # Call with in-range value
    result = check_sensor_thresholds(
        room_id='test-room-1',
        sensor_type='Temperature',
        current_value=3.0  # Within [0, 5]
    )
    
    assert result is None  # No alert created
    print("✓ No alert created for in-range value")
```

---

### Test 3: Threshold Exceeded (Alert Created)

**Goal**: Verify alert created when value exceeds threshold

```python
def test_sensor_out_of_range():
    """Alert SHOULD create if value out of range"""
    # Setup: Insert threshold
    threshold = {
        'room_id': 'test-room-2',
        'sensor_type': 'Temperature',
        'min_value': 0.0,
        'max_value': 5.0,
        'unit': '°C',
        'is_active': True
    }
    supabase.table('sensor_alert_thresholds').insert(threshold).execute()
    
    # Call with out-of-range value
    alert_id = check_sensor_thresholds(
        room_id='test-room-2',
        sensor_type='Temperature',
        current_value=28.5  # OUT of range [0, 5]
    )
    
    assert alert_id is not None  # Alert was created
    
    # Verify alert in database
    alert = supabase.table('alerts').select('*').eq('id', alert_id).execute()
    assert alert.data[0]['alert_level'] in ['critical', 'warning']
    assert alert.data[0]['triggered_value'] == 28.5
    
    print(f"✓ Alert created: {alert_id}")
```

---

### Test 4: Exception Handling

**Goal**: Verify exceptions don't crash the function

```python
def test_exception_handling():
    """Verify exceptions are caught, not raised"""
    # Call with invalid room_id (doesn't exist)
    result = check_sensor_thresholds(
        room_id='nonexistent-room',
        sensor_type='Temperature',
        current_value=100.0
    )
    
    # Should return None gracefully, not raise exception
    assert result is None
    print("✓ Exception handled gracefully")
```

---

## Integration Tests

### Test 5: MQTT → Alert Flow (End-to-End)

**Goal**: Verify alert is created when MQTT message arrives

**Setup**:
```bash
# Terminal 1: Start backend
cd backend
source venv/bin/activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2: Start MQTT subscriber
cd backend
source venv/bin/activate
python -c "from app.mqtt.subscriber import start_subscriber; start_subscriber()"

# Terminal 3: Publish MQTT message with high temperature
mosquitto_pub -h localhost -p 1883 -u CS1accord -P 1accord@team \
  -t "CS/gw1/110001/s001/r001" \
  -m '{
    "TS": "261120150000",
    "device": [{
      "id": 1,
      "slave_id": 1,
      "data": {"Temp1": "2850"}
    }]
  }'
```

**Expected Flow**:
1. MQTT message published (Temp1: 28.50°C)
2. Subscriber processes: scales to 28.50
3. Stores in cold_storage_conditions
4. check_sensor_thresholds() called
5. Checks thresholds for room
6. Value 28.50 exceeds max (e.g., 5.0)
7. Alert created in alerts table
8. Alert visible in frontend within 1 second

**Verify**:
```bash
# Check logs
sudo journalctl -u coldsense-backend -f | grep -i "alert\|threshold"

# Should see:
# "Created critical alert ... for Temperature in room ..."

# Check database
sqlite3 <<< "SELECT * FROM alerts WHERE alert_type = 'sensor_temperature' LIMIT 1;"
```

---

### Test 6: Frontend Display

**Goal**: Verify alert shows in Farmer/Owner dashboard

**Steps**:
1. Open FarmerDashboard
2. Go to Farmer Alerts page
3. Should see alert: "Temperature Out of Range: 28.5°C (max: 5°C)"
4. Blue "Acknowledge" button present
5. Click Acknowledge → Alert disappears

**Verify**:
```javascript
// Open browser console
fetch('http://localhost:8000/alerts/room/{room_id}')
  .then(r => r.json())
  .then(alerts => {
    console.log('Active alerts:', alerts);
    // Should show alert with alert_type='sensor_temperature'
  });
```

---

## Manual Testing (QA)

### Test 7: Create Alert Manually

**Goal**: Manually create alert to verify system end-to-end

```bash
# SSH to AWS
ssh -i "key.pem" ubuntu@52.21.241.47

# Run Python test
python3 -c "
from app.services.sensor_service import test_sensor_alert_creation
result = test_sensor_alert_creation(room_id='YOUR_ROOM_UUID', test_value=50.0)
print(f'Test result: {result}')
"
```

**Expected**: 
- Alert created in database
- Message: "✓ Test alert created successfully: {alert_id}"

---

### Test 8: Initialize Thresholds

**Goal**: Verify thresholds can be auto-initialized from product

```bash
python3 -c "
from app.services.sensor_service import init_default_thresholds_from_product
result = init_default_thresholds_from_product(
    room_id='YOUR_ROOM_UUID',
    product_id='APPLE_PRODUCT_UUID'
)
print(f'Thresholds initialized: {result}')
"
```

**Expected**:
- Returns True if new thresholds created
- Returns False if already exist
- Check database:
  ```sql
  SELECT * FROM sensor_alert_thresholds 
  WHERE room_id='YOUR_ROOM_UUID';
  ```

---

### Test 9: Real MQTT Sensor Data

**Goal**: Test with actual farm sensor readings

**Prerequisites**:
1. Sensors configured and publishing to MQTT
2. Thresholds defined for the room
3. Backend running with subscriber active

**Steps**:
1. Monitor sensor readings: `mosquitto_sub -t "CS/#" -v`
2. Wait for temperature to go out of range (or simulate)
3. Check backend logs: `sudo journalctl -u coldsense-backend -f`
4. Verify alert in database and frontend

**Monitor**:
```bash
# Watch logs for alerts
sudo journalctl -u coldsense-backend -f | grep -i "alert\|checked"

# Expected output:
# "Created warning alert ... for Temperature in room ..."
# "Stored 1 row in cold_storage_conditions with 7 sensors"
```

---

## Regression Tests

### Test 10: MQTT Processing Still Works

**Goal**: Verify existing MQTT flow not broken

```bash
# Publish normal MQTT message
mosquitto_pub -h localhost -p 1883 -u CS1accord -P 1accord@team \
  -t "CS/gw1/110001/s001/r001" \
  -m '{
    "TS": "261120150000",
    "device": [{
      "id": 1,
      "slave_id": 1,
      "data": {"Temp1": "250"}
    }]
  }'

# Verify in database
SELECT * FROM cold_storage_conditions 
WHERE room_id='room_id' 
ORDER BY recorded_at DESC LIMIT 1;

# Should have temperature_1 = 2.5 stored correctly
```

**Expected**:
- ✅ Data stored in cold_storage_conditions
- ✅ temperature_1 = 2.5
- ✅ recorded_at timestamp accurate
- ✅ No errors in logs

---

### Test 11: Door Alerts Still Work

**Goal**: Verify existing door functionality unchanged

```bash
# Publish door open message
mosquitto_pub -t "CS/gw1/110001/s001/r001" \
  -m '{"device": [{"data": {"DIGI": "on"}}]}'

# Verify door_status stored
SELECT door_status_1 FROM cold_storage_conditions 
WHERE room_id='room_id' 
ORDER BY recorded_at DESC LIMIT 1;

# Should be: "closed" (because "on" = closed in logic)
```

**Expected**:
- ✅ Door status stored correctly
- ✅ No alerts related to doors (Feature 2, not implemented yet)
- ✅ Existing flow unchanged

---

## Performance Tests

### Test 12: Latency Check

**Goal**: Verify sensor threshold checks don't slow MQTT processing

**Measurement**:
```python
import time

# Measure time to check thresholds
start = time.time()
check_sensor_thresholds(room_id='...', sensor_type='Temperature', current_value=28.5)
elapsed = time.time() - start

print(f"Threshold check took: {elapsed*1000:.2f}ms")
# Expected: < 50ms
```

**Target**: < 50ms per check

---

### Test 13: Alert Storm Prevention

**Goal**: Verify sensor oscillating doesn't create alert spam

**Scenario**: Temperature oscillates between 4.9°C and 5.1°C (crossing threshold)

**Expected Behavior**:
- MQTT arrives every 5 seconds with alternating values
- Alert created on first cross (5.1)
- Alert created again 5 seconds later (4.9 → back in range? Or still alert?)
- No duplicate alerts (same room, same sensor, same time window)

**Verify**:
```sql
SELECT COUNT(*) FROM alerts 
WHERE room_id='test-room' 
  AND alert_type='sensor_temperature' 
  AND created_at > NOW() - INTERVAL '1 minute';
  
-- Should be 2-3 alerts max, not 12
```

---

## Deployment Verification

### Pre-Production Checklist

- [ ] All unit tests pass
- [ ] All integration tests pass
- [ ] No regression in MQTT processing
- [ ] Latency acceptable (< 50ms)
- [ ] Exception handling verified
- [ ] Database constraints verified
- [ ] Backward compatibility confirmed
- [ ] Code reviewed by team
- [ ] Documentation complete
- [ ] Farmer + Owner UAT completed

### Production Deployment

```bash
# 1. Backup database
pg_dump database > backup_$(date +%s).sql

# 2. Run schema migration
# (Already done, tables exist)

# 3. Deploy new code
cd /home/ubuntu/coldsense/backend
git pull origin main
source venv/bin/activate
pip install -r requirements.txt

# 4. Restart service
sudo systemctl restart coldsense-backend

# 5. Verify logs
sudo journalctl -u coldsense-backend -n 50

# 6. Monitor for 1 hour
watch -n 5 'sudo journalctl -u coldsense-backend -n 20'
```

---

## Rollback Plan

If issues found:

```bash
# Stop service
sudo systemctl stop coldsense-backend

# Revert code
cd backend
git revert <commit_hash>

# Restart
sudo systemctl start coldsense-backend

# Or restore from backup
pg_restore backup_*.sql > /dev/null
```

---

## Success Criteria

✅ **Feature 1 is successful when**:

1. Sensor readings checked against thresholds automatically
2. Alerts created when thresholds exceeded
3. Alerts visible in Farmer/Owner dashboard within 1 second
4. No breaking changes to existing MQTT flow
5. No alert spam (< 10 alerts per hour under normal conditions)
6. Performance impact negligible (< 50ms per MQTT message)
7. Graceful error handling (no crashes)
8. Database integrity maintained

---

## Questions or Issues?

See: `backend/app/services/SENSOR_ALERTS_README.md` for full documentation
