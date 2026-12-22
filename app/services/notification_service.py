"""
app/services/notification_service.py — Business logic for notification operations.
"""
from typing import List
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, update

from app.core.auth import is_staff
from app.models.notification import Notification
from app.models.user import User
from app.schemas.notification import NotificationCreate, NotificationUpdate


class NotificationService:
    @staticmethod
    async def list_notifications(db: AsyncSession, current_user: User) -> List[Notification]:
        result = await db.execute(
            select(Notification)
            .where(Notification.user_id == current_user.id)
            .order_by(desc(Notification.created_at))
            .limit(200)
        )
        return list(result.scalars().all())

    @staticmethod
    async def mark_as_read(
        db: AsyncSession, notification_id: int, payload: NotificationUpdate, current_user: User
    ) -> Notification:
        result = await db.execute(
            select(Notification).where(Notification.id == notification_id)
        )
        notification = result.scalar_one_or_none()

        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Notification with id={notification_id} not found.",
            )

        if notification.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only update your own notifications.",
            )

        notification.is_read = payload.is_read
        await db.commit()
        await db.refresh(notification)
        return notification

    @staticmethod
    async def create_notification(
        db: AsyncSession, payload: NotificationCreate, current_user: User
    ) -> Notification:
        user_id = payload.user_id
        if user_id is None and payload.user_email and is_staff(current_user):
            found = await db.execute(
                select(User.id).where(func.lower(User.email) == payload.user_email.lower())
            )
            user_id = found.scalars().first()
            if user_id is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "No account for that email.")
        if user_id is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Recipient is required.")
        if user_id != current_user.id and not is_staff(current_user):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Access denied. You cannot notify other users."
            )

        notification = Notification(
            user_id=user_id,
            title=payload.title,
            message=payload.message,
            type=payload.type,
            is_read=False,
        )
        db.add(notification)
        await db.commit()
        await db.refresh(notification)
        return notification

    @staticmethod
    async def mark_all_as_read(db: AsyncSession, current_user: User) -> None:
        await db.execute(
            update(Notification)
            .where(Notification.user_id == current_user.id)
            .values(is_read=True)
        )
        await db.commit()
