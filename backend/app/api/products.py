"""
Products API
Manage products (Dragon Fruit, Avocado, Apple)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timezone

from app.database.supabase import supabase

router = APIRouter()

class ProductResponse(BaseModel):
    id: str
    name: str
    category: str
    min_temp: float
    max_temp: float
    optimal_temp: float
    min_humidity: float
    max_humidity: float
    shelf_life_days: int
    base_daily_kwh: float
    base_capacity: float
    selling_price: float
    crate_charge: float

class ProductCreate(BaseModel):
    name: str
    category: str
    min_temp: float
    max_temp: float
    optimal_temp: float
    min_humidity: float
    max_humidity: float
    shelf_life_days: int
    base_daily_kwh: float
    base_capacity: float
    selling_price: float
    crate_charge: Optional[float] = 1.5

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    min_temp: Optional[float] = None
    max_temp: Optional[float] = None
    optimal_temp: Optional[float] = None
    min_humidity: Optional[float] = None
    max_humidity: Optional[float] = None
    shelf_life_days: Optional[int] = None
    base_daily_kwh: Optional[float] = None
    base_capacity: Optional[float] = None
    selling_price: Optional[float] = None
    crate_charge: Optional[float] = None

@router.get("/", response_model=List[ProductResponse])
async def get_all_products():
    """
    Get all products
    """
    try:
        response = supabase.table("products").select("*").execute()
        return response.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch products: {str(e)}")

@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str):
    """
    Get a specific product by ID
    """
    try:
        response = supabase.table("products").select("*").eq("id", product_id).execute()
        
        if not response.data:
            raise HTTPException(status_code=404, detail="Product not found")
        
        return response.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch product: {str(e)}")

@router.get("/site/{site_id}", response_model=List[ProductResponse])
async def get_products_by_site(site_id: str):
    """
    Get products available for a specific site
    Based on site category and location
    """
    try:
        # Get facility details
        site_response = supabase.table("facilities").select("*").eq("id", site_id).execute()
        
        if not site_response.data:
            # Fall back to return all products if specific facility is not found
            response = supabase.table("products").select("*").execute()
            return response.data or []
        
        site = site_response.data[0]
        
        # Filter products by site category
        # Hamirpur (Exotic Fruits): Dragon Fruit, Avocado
        # Bajaura (Fruits): Apple
        if site["category"] == "Exotic Fruits":
            # Return Dragon Fruit and Avocado
            response = supabase.table("products").select("*").in_("name", ["Dragon Fruit", "Avocado"]).execute()
        elif site["category"] == "Fruits":
            # Return Apple
            response = supabase.table("products").select("*").eq("name", "Apple").execute()
        else:
            # Return all products for other categories
            response = supabase.table("products").select("*").execute()
        
        return response.data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch products for site: {str(e)}")

@router.post("/", response_model=ProductResponse)
async def create_product(product: ProductCreate):
    """
    Create a new product
    """
    try:
        product_data = product.dict()
        
        response = supabase.table("products").insert(product_data).execute()
        
        if not response.data:
            raise HTTPException(status_code=500, detail="Failed to create product")
        
        return response.data[0]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create product: {str(e)}")

@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(product_id: str, product: ProductUpdate):
    """
    Update an existing product
    """
    try:
        update_data = {k: v for k, v in product.dict().items() if v is not None}
        update_data["updated_at"] = datetime.now().isoformat()
        
        response = supabase.table("products").update(update_data).eq("id", product_id).execute()
        
        if not response.data:
            raise HTTPException(status_code=404, detail="Product not found")
        
        return response.data[0]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update product: {str(e)}")

@router.delete("/{product_id}")
async def delete_product(product_id: str):
    """
    Delete a product
    """
    try:
        response = supabase.table("products").delete().eq("id", product_id).execute()
        
        if not response.data:
            raise HTTPException(status_code=404, detail="Product not found")
        
        return {"message": "Product deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete product: {str(e)}")


# ── FEATURE 5: PRODUCT COMPATIBILITY CHECK ─────────────────────────────────────

class CompatibilityCheckResponse(BaseModel):
    product_id: str
    product_name: str
    compatible: bool
    reason: Optional[str] = None
    temperature_gap: Optional[float] = None
    humidity_gap: Optional[float] = None

@router.post("/compatibility/check/{product_id}/{room_id}", response_model=CompatibilityCheckResponse)
async def check_product_compatibility(product_id: str, room_id: str):
    """
    FEATURE 5: Check if a product is compatible with current room conditions.
    
    Compares product thresholds against:
    - Room's latest sensor readings (temperature, humidity)
    - Room's existing product compatibility matrix
    
    Returns compatibility status and gap analysis.
    """
    try:
        # Get product thresholds
        product_resp = supabase.table("products").select("*").eq("id", product_id).execute()
        if not product_resp.data:
            raise HTTPException(status_code=404, detail="Product not found")
        product = product_resp.data[0]
        
        # Get room's latest sensor readings
        sensor_resp = (
            supabase.table("cold_storage_conditions")
            .select("temperature_1, humidity_1")
            .eq("room_id", room_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        
        if not sensor_resp.data:
            raise HTTPException(status_code=404, detail="No sensor data for room")
        
        latest = sensor_resp.data[0]
        current_temp = latest.get("temperature_1", 25)
        current_humidity = latest.get("humidity_1", 65)
        
        # Check compatibility
        compatible = True
        reason_parts = []
        temp_gap = 0
        humidity_gap = 0
        
        if current_temp < product["min_temp"]:
            compatible = False
            temp_gap = product["min_temp"] - current_temp
            reason_parts.append(f"Too cold: {current_temp}°C < {product['min_temp']}°C (gap: {temp_gap:.1f}°C)")
        elif current_temp > product["max_temp"]:
            compatible = False
            temp_gap = current_temp - product["max_temp"]
            reason_parts.append(f"Too hot: {current_temp}°C > {product['max_temp']}°C (gap: {temp_gap:.1f}°C)")
        
        if current_humidity < product["min_humidity"]:
            compatible = False
            humidity_gap = product["min_humidity"] - current_humidity
            reason_parts.append(f"Too dry: {current_humidity}% < {product['min_humidity']}% (gap: {humidity_gap:.1f}%)")
        elif current_humidity > product["max_humidity"]:
            compatible = False
            humidity_gap = current_humidity - product["max_humidity"]
            reason_parts.append(f"Too humid: {current_humidity}% > {product['max_humidity']}% (gap: {humidity_gap:.1f}%)")
        
        reason = " | ".join(reason_parts) if reason_parts else "Product compatible with room conditions"
        
        # Log compatibility check
        try:
            supabase.table("product_compatibility_matrix").insert({
                "product_id": product_id,
                "room_id": room_id,
                "compatible": compatible,
                "current_temp": current_temp,
                "current_humidity": current_humidity,
                "checked_at": datetime.now(timezone.utc).isoformat()
            }).execute()
        except Exception as log_error:
            print(f"Warning: Failed to log compatibility check: {log_error}")
        
        return CompatibilityCheckResponse(
            product_id=product_id,
            product_name=product["name"],
            compatible=compatible,
            reason=reason,
            temperature_gap=temp_gap if temp_gap > 0 else None,
            humidity_gap=humidity_gap if humidity_gap > 0 else None
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to check compatibility: {str(e)}")


# ── FEATURE 6: SHELF LIFE TRACKING ─────────────────────────────────────────────

class ShelfLifeUpdateRequest(BaseModel):
    shelf_life_extended_days: int

class ShelfLifeResponse(BaseModel):
    product_id: str
    product_name: str
    base_shelf_life: int
    extended_days: int
    total_shelf_life: int
    farmer_batch_id: Optional[str] = None

@router.put("/{product_id}/shelf-life/{batch_id}", response_model=ShelfLifeResponse)
async def update_shelf_life(product_id: str, batch_id: str, request: ShelfLifeUpdateRequest):
    """
    FEATURE 6: Extend shelf life for a farmer batch based on storage conditions.
    
    Updates farmer_batch_products table with extended shelf life.
    Allows tracking how good conditions extended product lifespan.
    """
    try:
        # Get product
        product_resp = supabase.table("products").select("*").eq("id", product_id).execute()
        if not product_resp.data:
            raise HTTPException(status_code=404, detail="Product not found")
        product = product_resp.data[0]
        
        # Get batch
        batch_resp = (
            supabase.table("farmer_batch_products")
            .select("*")
            .eq("id", batch_id)
            .eq("product_id", product_id)
            .execute()
        )
        if not batch_resp.data:
            raise HTTPException(status_code=404, detail="Batch not found")
        
        batch = batch_resp.data[0]
        
        # Update shelf life extension
        update_resp = supabase.table("farmer_batch_products").update({
            "shelf_life_extended_days": request.shelf_life_extended_days,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }).eq("id", batch_id).execute()
        
        if not update_resp.data:
            raise HTTPException(status_code=500, detail="Failed to update shelf life")
        
        base_shelf_life = product["shelf_life_days"]
        total_shelf_life = base_shelf_life + request.shelf_life_extended_days
        
        return ShelfLifeResponse(
            product_id=product_id,
            product_name=product["name"],
            base_shelf_life=base_shelf_life,
            extended_days=request.shelf_life_extended_days,
            total_shelf_life=total_shelf_life,
            farmer_batch_id=batch_id
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update shelf life: {str(e)}")
