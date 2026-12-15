import logging
from typing import Annotated
from uuid import UUID, uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, HTTPException, Request
from starlette.status import HTTP_503_SERVICE_UNAVAILABLE

from app.core.config import Settings

logger = logging.getLogger(__name__)


def photo_content_type(key: str) -> str:
    return "image/webp" if key.endswith(".webp") else "image/jpeg"


class S3PhotoStorage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client = None
        self._bucket_ready = False

    @property
    def client(self):
        if not self.settings.s3_bucket:
            raise HTTPException(
                HTTP_503_SERVICE_UNAVAILABLE, "Хранилище фото пока не настроено"
            )
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=self.settings.s3_endpoint_url,
                region_name=self.settings.s3_region,
                aws_access_key_id=self.settings.s3_access_key_id.get_secret_value(),
                aws_secret_access_key=self.settings.s3_secret_access_key.get_secret_value(),
                config=Config(
                    signature_version="s3v4",
                    connect_timeout=15,
                    read_timeout=60,
                    retries={"max_attempts": 2, "mode": "standard"},
                    s3={"addressing_style": self.settings.s3_addressing_style},
                ),
            )
        return self._client

    def _ensure_bucket(self) -> None:
        """Создаёт бакет при первом обращении, если его ещё нет (ленивая инициализация)."""
        if self._bucket_ready:
            return
        try:
            self.client.head_bucket(Bucket=self.settings.s3_bucket)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code in ("404", "NoSuchBucket", "NotFound"):
                try:
                    self.client.create_bucket(Bucket=self.settings.s3_bucket)
                    logger.info("Created S3 bucket %s", self.settings.s3_bucket)
                except (BotoCoreError, ClientError) as create_exc:
                    raise HTTPException(
                        HTTP_503_SERVICE_UNAVAILABLE,
                        f"Не удалось создать бакет: {create_exc}",
                    ) from create_exc
            else:
                raise HTTPException(
                    HTTP_503_SERVICE_UNAVAILABLE,
                    f"Хранилище недоступно: {exc}",
                ) from exc
        except BotoCoreError as exc:
            raise HTTPException(
                HTTP_503_SERVICE_UNAVAILABLE,
                f"Хранилище недоступно: {exc}",
            ) from exc
        self._bucket_ready = True

    def upload_photo(self, contents: bytes, user_id: UUID) -> str:
        self._ensure_bucket()
        key = f"users/{user_id}/photos/{uuid4()}.webp"
        try:
            self.client.put_object(
                Bucket=self.settings.s3_bucket,
                Key=key,
                Body=contents,
                ContentType=photo_content_type(key),
                CacheControl="private, no-store",
            )
        except (BotoCoreError, ClientError) as exc:
            raise HTTPException(
                HTTP_503_SERVICE_UNAVAILABLE, f"Не удалось сохранить фото: {exc}"
            ) from exc
        return key

    def photo_url(self, key: str) -> str:
        self._ensure_bucket()
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self.settings.s3_bucket,
                    "Key": key,
                    "ResponseContentType": photo_content_type(key),
                    "ResponseCacheControl": "private, no-store",
                },
                ExpiresIn=self.settings.s3_presigned_url_expire_seconds,
            )
        except (BotoCoreError, ClientError) as exc:
            raise HTTPException(
                HTTP_503_SERVICE_UNAVAILABLE, "Не удалось получить ссылку на фото"
            ) from exc

    def read_photo(self, key: str) -> bytes:
        self._ensure_bucket()
        try:
            result = self.client.get_object(Bucket=self.settings.s3_bucket, Key=key)
            with result["Body"] as body:
                return body.read()
        except (BotoCoreError, ClientError) as exc:
            raise HTTPException(
                HTTP_503_SERVICE_UNAVAILABLE, "Не удалось прочитать фото"
            ) from exc

    def delete_photo(self, key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.settings.s3_bucket, Key=key)
        except (BotoCoreError, ClientError, HTTPException) as exc:
            logger.error("Photo cleanup failed: %s", type(exc).__name__)

    def close(self) -> None:
        if self._client is not None:
            self._client.close()


def get_photo_storage(request: Request) -> S3PhotoStorage:
    return request.app.state.photo_storage


PhotoStorage = Annotated[S3PhotoStorage, Depends(get_photo_storage)]
