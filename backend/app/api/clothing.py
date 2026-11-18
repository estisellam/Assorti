from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from app.ai.garment_analysis.vision_service import GarmentVisionService
from app.schemas.garment_vision_schema import GarmentVisionAnalysis

router = APIRouter(prefix="/clothing", tags=["Clothing"])

def get_vision_service() -> GarmentVisionService:
    return GarmentVisionService()

@router.post("/analyze-image", response_model=GarmentVisionAnalysis)
async def analyze_clothing_image(
    file: UploadFile = File(...),
    vision_service: GarmentVisionService = Depends(get_vision_service)
):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    image_bytes = await file.read()
    analysis = await vision_service.analyze_garment_image(image_bytes)

    if not analysis:
        raise HTTPException(
            status_code=500,
            detail="Failed to analyze image with local Vision AI"
        )

    return analysis