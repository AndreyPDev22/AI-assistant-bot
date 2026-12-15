from io import BytesIO
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import UploadFile
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.storage import S3PhotoStorage, photo_content_type

from app.users.migrate_photos import migrate_photos
from app.users.models import User
from app.users.photos import prepare_photo


@pytest.mark.parametrize("source", ["JPEG", "PNG", "WEBP"])
def test_webp_output(source):
    image = BytesIO()
    mode = "RGB" if source == "JPEG" else "RGBA"
    Image.new(mode, (32, 24)).save(image, format=source)
    image.seek(0)
    with Image.open(BytesIO(prepare_photo(UploadFile(image)))) as result:
        assert result.format == "WEBP"
        assert result.size == (32, 24)
        if mode == "RGBA":
            assert result.convert("RGBA").getpixel((0, 0))[3] == 0


def test_photo_migration():
    engine = create_engine("sqlite://")
    User.__table__.create(engine)
    image = BytesIO()
    Image.new("RGB", (128, 128), "blue").save(image, format="JPEG")
    storage = S3PhotoStorage(Mock(s3_bucket="test"))
    storage._client = Mock()
    storage._client.get_object.return_value = {"Body": BytesIO(image.getvalue())}
    user = User(
        id=uuid4(),
        email="test@example.org",
        password_hash="unused",
        first_name="Test",
        last_name="User",
        group="123",
        photo_key="old.jpg",
    )
    with Session(engine) as db:
        db.add(user)
        db.commit()
        assert photo_content_type(user.photo_key) == "image/jpeg"
        assert migrate_photos(db, storage) == 1
        assert user.photo_key.endswith(".webp")
        uploaded = storage.client.put_object.call_args.kwargs
        assert uploaded["Key"] == user.photo_key
        assert uploaded["ContentType"] == "image/webp"
        assert Image.open(BytesIO(uploaded["Body"])).format == "WEBP"
        storage.client.delete_object.assert_called_once_with(Bucket="test", Key="old.jpg")
        assert migrate_photos(db, storage) == 0
