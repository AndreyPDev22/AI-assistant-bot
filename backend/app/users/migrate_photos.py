"""Run python -m app.users.migrate_photos from the backend directory."""

from contextlib import closing
from io import BytesIO

from fastapi import UploadFile
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_session_factory
from app.core.storage import S3PhotoStorage

from app.users.models import User
from app.users.photos import prepare_photo


def migrate_photos(db: Session, storage: S3PhotoStorage) -> int:
    photos = db.execute(
        select(User.id, User.photo_key).where(User.photo_key.endswith(".jpg"))
    ).all()
    converted = 0
    for user_id, old_key in photos:
        original = storage.read_photo(old_key)
        contents = prepare_photo(UploadFile(BytesIO(original)))
        if not contents:
            continue
        new_key = storage.upload_photo(contents, user_id)
        try:
            # Keep a newer avatar if the user changed it during conversion.
            changed = db.scalar(
                update(User)
                .where(User.id == user_id, User.photo_key == old_key)
                .values(photo_key=new_key)
                .returning(User.id)
            )
        except Exception:
            db.rollback()
            storage.delete_photo(new_key)
            raise
        db.commit()
        if changed is None:
            storage.delete_photo(new_key)
        else:
            storage.delete_photo(old_key)
            converted += 1
    return converted


if __name__ == "__main__":
    settings = get_settings()
    sessions = create_session_factory(settings.database_url)
    with sessions() as db, closing(S3PhotoStorage(settings)) as storage:
        print(f"Converted to WebP: {migrate_photos(db, storage)}")
