from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import require_admin, get_current_active_user
from app.models.settings import SystemSettings as SystemSettingsModel
from app.models.user import User
from app.schemas.settings import (
    SystemSettings,
    SystemSettingsUpdate,
    CURRENCIES,
    LANGUAGES
)
from app.i18n import get_all_translations, get_translations_json

router = APIRouter(prefix="/settings", tags=["Settings"])


def get_or_create_settings(db: Session) -> SystemSettingsModel:
    """Get system settings or create default if not exists."""
    settings = db.query(SystemSettingsModel).filter(SystemSettingsModel.id == 1).first()
    if not settings:
        settings = SystemSettingsModel(id=1)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("/", response_model=SystemSettings)
async def get_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get current system settings (any authenticated user)."""
    settings = get_or_create_settings(db)
    return settings


@router.put("/", response_model=SystemSettings)
async def update_settings(
    settings_data: SystemSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Update system settings (Admin only)."""
    settings = get_or_create_settings(db)
    
    update_data = settings_data.model_dump(exclude_unset=True)
    
    # Validate currency
    if "currency" in update_data:
        valid_currencies = [c["code"] for c in CURRENCIES]
        if update_data["currency"] not in valid_currencies:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid currency. Must be one of: {', '.join(valid_currencies)}"
            )
        # Auto-set currency symbol
        for curr in CURRENCIES:
            if curr["code"] == update_data["currency"]:
                update_data["currency_symbol"] = curr["symbol"]
                break
    
    # Validate language
    if "language" in update_data:
        valid_languages = [l["code"] for l in LANGUAGES]
        if update_data["language"] not in valid_languages:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid language. Must be one of: {', '.join(valid_languages)}"
            )
    
    for field, value in update_data.items():
        setattr(settings, field, value)
    
    db.commit()
    db.refresh(settings)
    return settings


@router.get("/currencies")
async def get_currencies():
    """Get list of available currencies."""
    return CURRENCIES


@router.get("/languages")
async def get_languages():
    """Get list of available languages."""
    return LANGUAGES


@router.get("/translations/{lang}")
async def get_translations(lang: str):
    """Get all translations for a specific language."""
    valid_languages = [l["code"] for l in LANGUAGES]
    if lang not in valid_languages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid language. Must be one of: {', '.join(valid_languages)}"
        )
    return get_all_translations(lang)
