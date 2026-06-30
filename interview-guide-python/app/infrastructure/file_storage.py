"""S3-compatible file storage (RustFS / MinIO / AWS S3).

Uses aioboto3 for async S3 operations.
"""

import uuid

import aioboto3

from app.config import settings


async def upload_file(file_content: bytes, content_type: str, original_filename: str) -> tuple[str, str]:
    """上传文件到 S3/RustFS，返回 (storage_key, storage_url)."""
    storage_key = f"uploads/{uuid.uuid4().hex}/{original_filename}"

    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
    ) as s3:
        await s3.put_object(
            Bucket=settings.s3_bucket,
            Key=storage_key,
            Body=file_content,
            ContentType=content_type,
        )

    storage_url = f"{settings.s3_endpoint}/{settings.s3_bucket}/{storage_key}"
    return storage_key, storage_url


async def download_file(storage_key: str) -> bytes:
    """从 S3 下载文件内容."""
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
    ) as s3:
        response = await s3.get_object(Bucket=settings.s3_bucket, Key=storage_key)
        return await response["Body"].read()


async def delete_file(storage_key: str):
    """从 S3 删除文件."""
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
    ) as s3:
        await s3.delete_object(Bucket=settings.s3_bucket, Key=storage_key)


async def stream_file(storage_key: str):
    """从 S3 流式读取文件内容，返回异步生成器."""
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
    ) as s3:
        response = await s3.get_object(Bucket=settings.s3_bucket, Key=storage_key)
        body = response["Body"]
        chunk_size = 64 * 1024  # 64KB
        while True:
            chunk = await body.read(chunk_size)
            if not chunk:
                break
            yield chunk
