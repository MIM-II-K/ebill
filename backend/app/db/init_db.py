import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app import crud, schemas
from app.core.config import settings

logger = logging.getLogger(__name__)


async def init_db(db: AsyncSession) -> None:
    # Check if superuser exists
    user = await crud.user.get_by_email(db, email="admin@invoiceflow.ai")
    if not user:
        user_in = schemas.UserCreate(
            email="admin@invoiceflow.ai",
            password="AdminPassword123!",
            full_name="System Administrator",
            is_superuser=True,
        )
        user = await crud.user.create(db, obj_in=user_in)
        logger.info(f"Superuser initialized: {user.email}")
    else:
        logger.info("Superuser already initialized.")