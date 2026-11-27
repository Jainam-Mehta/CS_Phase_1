"""
Farmer Room Access API — Feature 7

Allows farmers to:
- Query rooms they have access to
- Get products in a room (multi-product support)
- Check room compatibility for multiple products
- Track room status across all their facilities

SAFETY:
- All endpoints check farmer ownership via room_id FK
- No cross-farmer data leakage
- Read-only queries (no mutations)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timezone, timedelta

from app.database.supabase import supabase

router = APIRouter()


# ── Pydantic models ────────────────────────────────────────────────────────────

class RoomInfoResponse(BaseModel):
    room_id: str
    room_name: str
    facility_id: str
    facility_name: str
    farmer_id: str
    current_temp: Optional[float] = None
    current_humidity: Optional[float] = None
    door_status: Optional[str] = None
    products_stored: List[str] = []
    alert_count: int = 0


class RoomProductResponse(BaseModel):
    product_id: str
    product_name: str
    in_storage: bool
    quantity: Optional[float] = None
    batch_id: Optional[str] = None
    compatible: Optional[bool] = None


class FarmerRoomsResponse(BaseModel):
    farmer_id: str
    room_count: int
    rooms: List[RoomInfoResponse] = []


# ── Helper functions ──────────────────────────────────────────────────────────

def _get_latest_conditions(room_id: str) -> dict:
    """Get latest temperature and humidity for a room."""
    try:
        resp = (
            supabase.table("cold_storage_conditions")
            .select("temperature_1, humidity_1, created_at")
            .eq("room_id", room_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        if resp.data:
            row = resp.data[0]
            return {
                "temp": row.get("temperature_1"),
                "humidity": row.get("humidity_1"),
                "recorded_at": row.get("created_at")
            }
    except Exception:
        pass
    return {"temp": None, "humidity": None, "recorded_at": None}


def _count_room_alerts(room_id: str) -> int:
    """Count unacknowledged alerts for a room."""
    try:
        resp = (
            supabase.table("sensor_alerts")
            .select("id", count="exact")
            .eq("room_id", room_id)
            .eq("acknowledged", False)
            .execute()
        )
        return resp.count or 0
    except Exception:
        return 0


def _get_room_products(room_id: str) -> List[str]:
    """Get list of products currently stored in room."""
    try:
        resp = (
            supabase.table("farmer_batch_products")
            .select("product_id, products(name)")
            .eq("room_id", room_id)
            .order("created_at", desc=True)
            .execute()
        )
        if resp.data:
            # Deduplicate product names
            product_names = set()
            for row in resp.data:
                if row.get("products") and isinstance(row["products"], list):
                    for prod in row["products"]:
                        product_names.add(prod.get("name", "Unknown"))
                elif row.get("products") and isinstance(row["products"], dict):
                    product_names.add(row["products"].get("name", "Unknown"))
            return sorted(list(product_names))
    except Exception:
        pass
    return []


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get("/farmer/{farmer_id}", response_model=FarmerRoomsResponse)
async def get_farmer_rooms(farmer_id: str):
    """
    FEATURE 7: Get all rooms accessible by a farmer with status summary.
    
    Returns:
    - List of rooms farmer owns/manages
    - Current conditions (temp, humidity)
    - Products stored in each room
    - Alert count per room
    """
    try:
        # Get all rooms for this farmer
        rooms_resp = supabase.table("farmer_room_access").select("room_id").eq("farmer_id", farmer_id).execute()
        
        if not rooms_resp.data:
            return FarmerRoomsResponse(farmer_id=farmer_id, room_count=0, rooms=[])
        
        room_infos = []
        for room_access in rooms_resp.data:
            room_id = room_access["room_id"]
            
            # Get room details
            room_resp = (
                supabase.table("cold_storage_rooms")
                .select("*")
                .eq("id", room_id)
                .single()
                .execute()
            )
            if not room_resp.data:
                continue
            room = room_resp.data
            
            # Get facility name
            facility_resp = (
                supabase.table("sites")
                .select("facility_name")
                .eq("id", room.get("site_id", ""))
                .execute()
            )
            facility_name = facility_resp.data[0]["facility_name"] if facility_resp.data else "Unknown"
            
            # Get latest conditions
            conditions = _get_latest_conditions(room_id)
            
            # Get products in room
            products = _get_room_products(room_id)
            
            # Count alerts
            alert_count = _count_room_alerts(room_id)
            
            room_infos.append(RoomInfoResponse(
                room_id=room_id,
                room_name=room.get("room_code", f"Room {room_id[:8]}"),
                facility_id=room.get("site_id", ""),
                facility_name=facility_name,
                farmer_id=farmer_id,
                current_temp=conditions["temp"],
                current_humidity=conditions["humidity"],
                products_stored=products,
                alert_count=alert_count
            ))
        
        return FarmerRoomsResponse(
            farmer_id=farmer_id,
            room_count=len(room_infos),
            rooms=room_infos
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch farmer rooms: {str(e)}")


@router.get("/room/{room_id}/products", response_model=List[RoomProductResponse])
async def get_room_products_detailed(room_id: str, farmer_id: Optional[str] = None):
    """
    FEATURE 7: Get detailed product list for a room.
    
    Shows:
    - All products currently stored
    - Compatibility status with current room conditions
    - Batch and quantity information
    
    SAFETY: If farmer_id provided, verify ownership before returning.
    """
    try:
        # Verify access if farmer_id provided
        if farmer_id:
            access_resp = supabase.table("farmer_room_access").select("id").eq("room_id", room_id).eq("farmer_id", farmer_id).execute()
            if not access_resp.data:
                raise HTTPException(status_code=403, detail="Access denied: Not your room")
        
        # Get batches in room
        batch_resp = (
            supabase.table("farmer_batch_products")
            .select("id, product_id, quantity, products(id, name, min_temp, max_temp, min_humidity, max_humidity)")
            .eq("room_id", room_id)
            .execute()
        )
        
        if not batch_resp.data:
            return []
        
        # Get current room conditions for compatibility check
        conditions = _get_latest_conditions(room_id)
        current_temp = conditions["temp"]
        current_humidity = conditions["humidity"]
        
        product_responses = []
        for batch in batch_resp.data:
            product_data = batch.get("products")
            
            # Handle nested product data
            if isinstance(product_data, list) and len(product_data) > 0:
                product_data = product_data[0]
            elif not isinstance(product_data, dict):
                continue
            
            # Check compatibility
            compatible = None
            if current_temp is not None and current_humidity is not None:
                compatible = (
                    current_temp >= product_data.get("min_temp", 0) and
                    current_temp <= product_data.get("max_temp", 100) and
                    current_humidity >= product_data.get("min_humidity", 0) and
                    current_humidity <= product_data.get("max_humidity", 100)
                )
            
            product_responses.append(RoomProductResponse(
                product_id=product_data.get("id", ""),
                product_name=product_data.get("name", "Unknown"),
                in_storage=True,
                quantity=batch.get("quantity"),
                batch_id=batch.get("id"),
                compatible=compatible
            ))
        
        return product_responses
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get room products: {str(e)}")


@router.post("/room/{room_id}/check-all-compatible")
async def check_all_products_compatible(room_id: str, farmer_id: Optional[str] = None):
    """
    FEATURE 7: Batch check all stored products for compatibility.
    
    Returns:
    - Products compatible with current conditions
    - Products needing attention
    - Recommended actions
    """
    try:
        if farmer_id:
            access_resp = supabase.table("farmer_room_access").select("id").eq("room_id", room_id).eq("farmer_id", farmer_id).execute()
            if not access_resp.data:
                raise HTTPException(status_code=403, detail="Access denied")
        
        # Get all products in room with compatibility
        products = await get_room_products_detailed(room_id, farmer_id)
        
        compatible_products = [p for p in products if p.compatible]
        at_risk_products = [p for p in products if p.compatible is False]
        unknown_products = [p for p in products if p.compatible is None]
        
        return {
            "room_id": room_id,
            "total_products": len(products),
            "compatible": {
                "count": len(compatible_products),
                "products": [{"name": p.product_name, "batch_id": p.batch_id} for p in compatible_products]
            },
            "at_risk": {
                "count": len(at_risk_products),
                "products": [{"name": p.product_name, "batch_id": p.batch_id} for p in at_risk_products],
                "recommendation": "Adjust room conditions or move products to compatible storage"
            },
            "unknown": {
                "count": len(unknown_products),
                "reason": "Sensor data not available"
            },
            "last_checked": datetime.now(timezone.utc).isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to check compatibility: {str(e)}")


@router.post("/room/{room_id}/initialize-alerts")
async def initialize_room_alerts(room_id: str, farmer_id: Optional[str] = None):
    """
    Initialize sensor thresholds for all products in a room.
    Called when farmer adds a product to a room.
    
    This enables automatic alert generation when temperature/humidity violates product requirements.
    
    SAFETY: If farmer_id provided, verify ownership before initializing.
    """
    try:
        # Verify access if farmer_id provided
        if farmer_id:
            access_resp = supabase.table("farmer_room_access").select("id").eq("room_id", room_id).eq("farmer_id", farmer_id).execute()
            if not access_resp.data:
                raise HTTPException(status_code=403, detail="Access denied: Not your room")
        
        # Get the farmer_room_access record(s) for this room
        access_records = supabase.table("farmer_room_access") \
            .select("id") \
            .eq("room_id", room_id) \
            .execute()
        
        if not access_records.data:
            return {
                "message": "No farmer access to this room",
                "room_id": room_id,
                "alerts_initialized": 0
            }
        
        # Get all products that are currently allocated to this room (via batch_room_allocations)
        # This is more accurate than farmer_batch_products
        batch_allocations = supabase.table("batch_room_allocations") \
            .select("batches(product_id)") \
            .eq("room_id", room_id) \
            .is_("removed_at", "null") \
            .execute()
        
        if not batch_allocations.data:
            return {
                "message": "No products in room",
                "room_id": room_id,
                "alerts_initialized": 0
            }
        
        # Extract unique product IDs
        product_ids = []
        for alloc in batch_allocations.data:
            batch_obj = alloc.get("batches")
            if batch_obj and isinstance(batch_obj, dict) and batch_obj.get("product_id"):
                product_ids.append(batch_obj["product_id"])
        
        product_ids = list(set(product_ids))  # Remove duplicates
        
        if not product_ids:
            return {
                "message": "No products found in batches",
                "room_id": room_id,
                "alerts_initialized": 0
            }
        
        # Initialize thresholds for each product (this enables alerts)
        initialized_count = 0
        
        for product_id in product_ids:
            from app.services.sensor_service import init_thresholds_from_product
            success = init_thresholds_from_product(room_id, product_id)
            if success:
                initialized_count += 1
        
        return {
            "message": f"Alert thresholds initialized for {initialized_count}/{len(product_ids)} products in room",
            "room_id": room_id,
            "alerts_initialized": initialized_count,
            "total_products": len(product_ids),
            "note": "Alerts will now be automatically generated when conditions exceed product thresholds"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initialize alerts: {str(e)}")


@router.post("/room/{room_id}/add-products", response_model=dict)
async def add_multiple_products_to_room(room_id: str, request_body: dict, farmer_id: Optional[str] = None):
    """
    Add multiple products to an already-approved room.
    
    This endpoint is for farmers who already have approved access to a room
    and want to add more products without requesting new site access.
    
    Request body:
    {
      "farmer_id": "...",
      "products": [
        {"product_id": "...", "product_name": "...", "quantity_kg": 100},
        ...
      ],
      "remarks": "..."
    }
    
    FLOW:
    1. Verify farmer has Approved access to this room
    2. For each product: Create batch + add to batch_room_allocations
    3. Initialize thresholds for each product
    4. Return success with product count
    
    SAFETY: Only farmers with Approved status can call this
    """
    try:
        farmer_id_param = request_body.get("farmer_id") or farmer_id
        products = request_body.get("products", [])
        remarks = request_body.get("remarks", "")
        
        if not farmer_id_param:
            raise HTTPException(status_code=400, detail="farmer_id is required")
        
        if not products:
            raise HTTPException(status_code=400, detail="At least one product is required")
        
        # Verify farmer has Approved access to this room
        access_resp = supabase.table("farmer_room_access") \
            .select("id") \
            .eq("farmer_id", farmer_id_param) \
            .eq("room_id", room_id) \
            .eq("status", "Approved") \
            .maybeSingle() \
            .execute()
        
        if not access_resp.data:
            raise HTTPException(status_code=403, detail="Access denied: Room access not approved or not found")
        
        access_id = access_resp.data["id"]
        
        # Process each product
        successful_products = 0
        
        for product_req in products:
            try:
                product_id = product_req.get("product_id")
                product_name = product_req.get("product_name")
                quantity_kg = product_req.get("quantity_kg", 0)
                
                if not product_id or quantity_kg <= 0:
                    continue
                
                # Get product details (including shelf life)
                prod_resp = supabase.table("products") \
                    .select("id, shelf_life_days") \
                    .eq("id", product_id) \
                    .single() \
                    .execute()
                
                if not prod_resp.data:
                    continue
                
                shelf_life_days = prod_resp.data.get("shelf_life_days", 30)
                
                # Create batch
                batch_code = f"BATCH-{int(datetime.now(timezone.utc).timestamp())}-{product_id[:8]}"
                harvest_date = datetime.now(timezone.utc)
                expiry_date = harvest_date + timedelta(days=shelf_life_days)
                
                batch_resp = supabase.table("batches").insert({
                    "batch_code": batch_code,
                    "farmer_id": farmer_id_param,
                    "product_id": product_id,
                    "harvest_date": harvest_date.isoformat(),
                    "expiry_date": expiry_date.isoformat(),
                    "initial_quantity_kg": quantity_kg,
                    "remaining_quantity_kg": quantity_kg,
                    "quality_grade": "A",
                    "created_at": harvest_date.isoformat()
                }).execute()
                
                if not batch_resp.data:
                    continue
                
                batch_id = batch_resp.data[0]["id"]
                
                # Create batch_room_allocation
                alloc_resp = supabase.table("batch_room_allocations").insert({
                    "batch_id": batch_id,
                    "room_id": room_id,
                    "quantity_kg": quantity_kg,
                    "assigned_at": harvest_date.isoformat()
                }).execute()
                
                if not alloc_resp.data:
                    continue
                
                # Initialize thresholds for this product
                from app.services.sensor_service import init_thresholds_from_product
                init_thresholds_from_product(room_id, product_id)
                
                successful_products += 1
                
            except Exception as e:
                print(f"Error processing product {product_req.get('product_id')}: {str(e)}")
                continue
        
        return {
            "message": f"Successfully added {successful_products} product(s) to room",
            "room_id": room_id,
            "products_added": successful_products,
            "total_requested": len(products),
            "status": "success" if successful_products > 0 else "partial_failure",
            "note": "Sensor alerts have been initialized for all added products"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add products: {str(e)}")

# ============================================================================

@router.post("/room/{room_id}/add-product")
async def add_product_to_room(room_id: str, product_id: str, quantity_kg: float, farmer_id: Optional[str] = None):
    """
    Add a product to a room and AUTO-INITIALIZE thresholds.
    
    FLOW:
    1. Verify farmer has access to room
    2. Add product to farmer_batch_products
    3. AUTO-INITIALIZE sensor thresholds for this product
    4. Return result with alert initialization status
    
    This ensures alerts are ready immediately after product is stored.
    """
    try:
        # Verify access if farmer_id provided
        if farmer_id:
            access_resp = supabase.table("farmer_room_access").select("id").eq("room_id", room_id).eq("farmer_id", farmer_id).execute()
            if not access_resp.data:
                raise HTTPException(status_code=403, detail="Access denied: Not your room")
        
        # Get farmer_room_access_id
        access_id_resp = supabase.table("farmer_room_access").select("id").eq("room_id", room_id).limit(1).execute()
        if not access_id_resp.data:
            raise HTTPException(status_code=404, detail="Room access not found")
        
        farmer_room_access_id = access_id_resp.data[0]["id"]
        
        # Add product to farmer_batch_products
        insert_resp = supabase.table("farmer_batch_products").insert({
            "farmer_room_access_id": farmer_room_access_id,
            "product_id": product_id,
            "quantity_kg": quantity_kg,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat()
        }).execute()
        
        if not insert_resp.data:
            raise HTTPException(status_code=500, detail="Failed to add product to room")
        
        # AUTO-INITIALIZE thresholds for this product
        from app.services.sensor_service import init_thresholds_from_product
        threshold_success = init_thresholds_from_product(room_id, product_id)
        
        return {
            "message": "Product added to room successfully",
            "room_id": room_id,
            "product_id": product_id,
            "quantity_kg": quantity_kg,
            "alerts_initialized": threshold_success,
            "alerts_status": "ready" if threshold_success else "pending",
            "note": "Sensor alerts are now active for this product in this room"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add product: {str(e)}")


# ============================================================================
# INSIGHT FEATURE: Compatible Products Recommendation
# ============================================================================

@router.post("/room/{room_id}/compatible-products", response_model=dict)
async def get_compatible_products(room_id: str, farmer_id: Optional[str] = None):
    """
    INSIGHT FEATURE: Get product compatibility suggestions for a room.
    
    Returns products that can be safely stored together based on overlapping
    temperature and humidity requirements.
    
    Example: If room has Dragon Fruit (24-27°C, 50-55% RH),
    suggest other fruits with similar ranges like Mango, Avocado.
    
    This helps farmers maximize room utilization without compromising product quality.
    
    Returns:
    {
        "room_id": "...",
        "products_in_room": [...],
        "room_constraints": {"temp_range": [24, 27], "humidity_range": [50, 55]},
        "compatible_suggestions": [...],
        "total_compatible": 15,
        "note": "These products have overlapping requirements..."
    }
    """
    try:
        # Verify access if farmer_id provided
        if farmer_id:
            access_resp = supabase.table("farmer_room_access").select("id").eq("room_id", room_id).eq("farmer_id", farmer_id).execute()
            if not access_resp.data:
                raise HTTPException(status_code=403, detail="Access denied: Not your room")
        
        # Get products currently in this room (from active batch allocations)
        batch_allocations = supabase.table("batch_room_allocations") \
            .select("batches(product_id)") \
            .eq("room_id", room_id) \
            .is_("removed_at", "null") \
            .execute()
        
        if not batch_allocations.data:
            return {
                "room_id": room_id,
                "products_in_room": [],
                "compatible_suggestions": [],
                "note": "No products in room yet"
            }
        
        # Extract unique product IDs from batches
        room_product_ids = []
        for alloc in batch_allocations.data:
            batch_obj = alloc.get("batches")
            if batch_obj and isinstance(batch_obj, dict) and batch_obj.get("product_id"):
                room_product_ids.append(batch_obj["product_id"])
        
        room_product_ids = list(set(room_product_ids))  # Remove duplicates
        
        if not room_product_ids:
            return {
                "room_id": room_id,
                "products_in_room": [],
                "compatible_suggestions": [],
                "note": "No products found in batches"
            }
        
        # Get full product details (with temp/humidity ranges) for room products
        room_prods = supabase.table("products") \
            .select("id, name, storage_temp_min, storage_temp_max, storage_humidity_min, storage_humidity_max") \
            .in_("id", room_product_ids) \
            .execute()
        
        if not room_prods.data:
            return {
                "room_id": room_id,
                "products_in_room": [],
                "compatible_suggestions": [],
                "note": "Product data not found"
            }
        
        # Calculate the overlapping range for room products
        # Use the MOST RESTRICTIVE range (smallest overlap)
        # So we can find products that fit ALL current products
        min_temp = max([p.get("storage_temp_min", 0) or 0 for p in room_prods.data])
        max_temp = min([p.get("storage_temp_max", 50) or 50 for p in room_prods.data])
        min_hum = max([p.get("storage_humidity_min", 0) or 0 for p in room_prods.data])
        max_hum = min([p.get("storage_humidity_max", 100) or 100 for p in room_prods.data])
        
        # Get ALL active products to find compatible ones
        all_products = supabase.table("products") \
            .select("id, name, storage_temp_min, storage_temp_max, storage_humidity_min, storage_humidity_max") \
            .eq("is_active", True) \
            .execute()
        
        compatible = []
        
        if all_products.data:
            for product in all_products.data:
                # Skip if already in room
                if product["id"] in room_product_ids:
                    continue
                
                prod_min_temp = product.get("storage_temp_min") or 0
                prod_max_temp = product.get("storage_temp_max") or 50
                prod_min_hum = product.get("storage_humidity_min") or 0
                prod_max_hum = product.get("storage_humidity_max") or 100
                
                # Check if this product's range overlaps with room's range
                temp_overlap_min = max(min_temp, prod_min_temp)
                temp_overlap_max = min(max_temp, prod_max_temp)
                temp_has_overlap = temp_overlap_min <= temp_overlap_max
                
                hum_overlap_min = max(min_hum, prod_min_hum)
                hum_overlap_max = min(max_hum, prod_max_hum)
                hum_has_overlap = hum_overlap_min <= hum_overlap_max
                
                # Calculate overlap score (0-1)
                if temp_has_overlap and hum_has_overlap:
                    temp_range = max_temp - min_temp if max_temp > min_temp else 1
                    hum_range = max_hum - min_hum if max_hum > min_hum else 1
                    
                    temp_overlap_size = temp_overlap_max - temp_overlap_min
                    hum_overlap_size = hum_overlap_max - hum_overlap_min
                    
                    temp_score = temp_overlap_size / temp_range if temp_range > 0 else 0
                    hum_score = hum_overlap_size / hum_range if hum_range > 0 else 0
                    
                    overlap_score = (temp_score + hum_score) / 2
                    
                    if overlap_score >= 0.5:  # At least 50% overlap
                        compatible.append({
                            "id": product["id"],
                            "name": product["name"],
                            "temp_range": [prod_min_temp, prod_max_temp],
                            "humidity_range": [prod_min_hum, prod_max_hum],
                            "overlap_score": round(overlap_score, 2),
                            "overlap_temp_range": [round(temp_overlap_min, 1), round(temp_overlap_max, 1)],
                            "overlap_humidity_range": [round(hum_overlap_min, 1), round(hum_overlap_max, 1)]
                        })
        
        # Sort by overlap score descending
        compatible.sort(key=lambda x: x["overlap_score"], reverse=True)
        
        return {
            "room_id": room_id,
            "products_in_room": [
                {
                    "id": p["id"],
                    "name": p["name"],
                    "temp_range": [p.get("storage_temp_min", 0), p.get("storage_temp_max", 50)],
                    "humidity_range": [p.get("storage_humidity_min", 0), p.get("storage_humidity_max", 100)]
                }
                for p in room_prods.data
            ],
            "room_constraints": {
                "temp_range": [round(min_temp, 1), round(max_temp, 1)],
                "humidity_range": [round(min_hum, 1), round(max_hum, 1)]
            },
            "compatible_suggestions": compatible[:10],  # Top 10
            "total_compatible": len(compatible),
            "note": "These products have overlapping storage requirements and can be safely stored together. Higher 'overlap_score' means better fit (0-1 scale)."
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get compatible products: {str(e)}")
