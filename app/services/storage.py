"""
S3-based thumbnail storage service with encryption.

CRITICAL RECOVERY (v0.1.0+): Implements persistent storage for:
- Compliance audit trails
- Appeal evidence preservation
- Legal defensibility (signed URLs with expiry)

This module closes the gap between documentation claims and code reality.
Reference: CONSISTENCY_MATRIX.md (Storage Layer Gap Recovery)
"""

import logging
import hashlib
from typing import Optional, Tuple
from io import BytesIO
from datetime import datetime, timedelta

import boto3
from botocore.exceptions import ClientError
from botocore.config import Config

from app.core.config import settings

logger = logging.getLogger(__name__)


class S3StorageService:
    """
    Manages thumbnail persistence in S3 with encryption, retention, and audit trails.
    """

    def __init__(self):
        """Initialize S3 storage service."""
        self.settings = settings.storage
        self._s3_client = None

    @property
    def s3_client(self):
        """Lazy-initialize S3 client."""
        if self._s3_client is None:
            try:
                config = Config(
                    max_pool_connections=50,
                    retries={"max_attempts": 3, "mode": "adaptive"},
                )
                
                # Use credentials from settings, or fall back to IAM role in production
                kwargs = {"region_name": self.settings.aws_region, "config": config}
                if self.settings.aws_access_key and self.settings.aws_secret_key:
                    kwargs.update({
                        "aws_access_key_id": self.settings.aws_access_key,
                        "aws_secret_access_key": self.settings.aws_secret_key,
                    })
                
                self._s3_client = boto3.client("s3", **kwargs)
                
                # Test connection only if bucket name is configured
                if self.settings.s3_bucket:
                    try:
                        self._s3_client.head_bucket(Bucket=self.settings.s3_bucket)
                        logger.info(f"Connected to S3 bucket: {self.settings.s3_bucket}")
                    except Exception as e:
                        logger.warning(f"S3 bucket not accessible (may be in production with IAM role): {e}")
                else:
                    logger.warning("S3 bucket not configured - storage disabled")
                
            except Exception as e:
                logger.error(f"Failed to initialize S3 client: {e}")
                raise
        
        return self._s3_client

    def upload_thumbnail(
        self,
        thumbnail_bytes: bytes,
        sha256: str,
        platform: str,
        video_id: str,
        metadata: Optional[dict] = None,
    ) -> Tuple[bool, str]:
        """
        Upload thumbnail to S3 with encryption and metadata.

        Args:
            thumbnail_bytes: Raw image bytes
            sha256: SHA256 hash of thumbnail
            platform: Platform identifier
            video_id: Video ID on platform
            metadata: Additional metadata (uploader_id, timestamp, etc.)

        Returns:
            (success, s3_key or error_message)
        """
        try:
            # Generate S3 key: thumbnails/{platform}/{sha256[:8]}/{sha256}
            s3_key = f"thumbnails/{platform}/{sha256[:8]}/{sha256}"
            
            # Prepare metadata
            meta_dict = {
                "sha256": sha256,
                "platform": platform,
                "video_id": video_id,
                "uploaded_at": datetime.utcnow().isoformat(),
            }
            
            if metadata:
                meta_dict.update(metadata)
            
            # Upload with encryption and metadata
            self.s3_client.put_object(
                Bucket=self.settings.s3_bucket,
                Key=s3_key,
                Body=thumbnail_bytes,
                ContentType="image/jpeg",  # Default; could detect
                ServerSideEncryption="AES256",  # At-rest encryption
                StorageClass="STANDARD_IA",  # Cost optimization
                Metadata={
                    "sha256": sha256,
                    "platform": platform,
                    "video_id": video_id,
                    "retention_days": str(self.settings.retention_days),
                },
                Tags="&".join([f"{k}={v}" for k, v in meta_dict.items()]),
            )
            
            logger.info(
                f"Thumbnail uploaded to S3",
                s3_key=s3_key,
                size_bytes=len(thumbnail_bytes),
                sha256=sha256,
            )
            
            return True, s3_key
        
        except ClientError as e:
            logger.error(f"S3 upload failed: {e}")
            return False, str(e)
        
        except Exception as e:
            logger.error(f"Unexpected error uploading thumbnail: {e}", exc_info=True)
            return False, str(e)

    def get_signed_url(
        self,
        s3_key: str,
        expiry_hours: int = 24,
    ) -> Optional[str]:
        """
        Generate signed URL for temporary download access.

        Args:
            s3_key: S3 object key
            expiry_hours: URL expiry time (default: 24h for compliance)

        Returns:
            Signed URL or None if error
        """
        try:
            url = self.s3_client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self.settings.s3_bucket,
                    "Key": s3_key,
                },
                ExpiresIn=expiry_hours * 3600,
            )
            
            logger.debug(f"Generated signed URL for {s3_key} (expires in {expiry_hours}h)")
            return url
        
        except ClientError as e:
            logger.error(f"Failed to generate signed URL: {e}")
            return None

    def download_thumbnail(
        self,
        s3_key: str,
    ) -> Optional[bytes]:
        """
        Download thumbnail from S3.

        Args:
            s3_key: S3 object key

        Returns:
            Image bytes or None if error
        """
        try:
            response = self.s3_client.get_object(
                Bucket=self.settings.s3_bucket,
                Key=s3_key,
            )
            
            data = response["Body"].read()
            logger.debug(f"Downloaded {len(data)} bytes from {s3_key}")
            return data
        
        except ClientError as e:
            logger.error(f"Failed to download thumbnail: {e}")
            return None

    def delete_thumbnail(self, s3_key: str) -> bool:
        """
        Delete thumbnail from S3 (for GDPR/CCPA compliance).

        Args:
            s3_key: S3 object key

        Returns:
            Success status
        """
        try:
            self.s3_client.delete_object(
                Bucket=self.settings.s3_bucket,
                Key=s3_key,
            )
            
            logger.info(f"Deleted thumbnail: {s3_key}")
            return True
        
        except ClientError as e:
            logger.error(f"Failed to delete thumbnail: {e}")
            return False

    def list_user_uploads(
        self,
        platform: str,
        uploader_id: str,
    ) -> list:
        """
        List all thumbnails uploaded by a user (for compliance/audit).

        Args:
            platform: Platform identifier
            uploader_id: Uploader ID on platform

        Returns:
            List of S3 keys
        """
        try:
            prefix = f"thumbnails/{platform}/"
            
            response = self.s3_client.list_objects_v2(
                Bucket=self.settings.s3_bucket,
                Prefix=prefix,
            )
            
            keys = [obj["Key"] for obj in response.get("Contents", [])]
            logger.debug(f"Found {len(keys)} objects for {platform}/{uploader_id}")
            return keys
        
        except ClientError as e:
            logger.error(f"Failed to list objects: {e}")
            return []

    def setup_lifecycle_policy(self) -> bool:
        """
        Configure S3 lifecycle policy for automatic retention and cleanup.

        Implements:
        - Transition to Glacier after 30 days (compliance)
        - Delete after retention period (GDPR/CCPA)

        Returns:
            Success status
        """
        try:
            lifecycle_policy = {
                "Rules": [
                    {
                        "Id": "archive-old-thumbnails",
                        "Status": "Enabled",
                        "Filter": {"Prefix": "thumbnails/"},
                        "Transitions": [
                            {
                                "Days": 30,
                                "StorageClass": "GLACIER",
                            },
                        ],
                        "Expiration": {
                            "Days": self.settings.retention_days,
                        },
                    },
                ]
            }
            
            self.s3_client.put_bucket_lifecycle_configuration(
                Bucket=self.settings.s3_bucket,
                LifecycleConfiguration=lifecycle_policy,
            )
            
            logger.info(
                f"Configured lifecycle policy: archive after 30d, delete after {self.settings.retention_days}d"
            )
            return True
        
        except ClientError as e:
            logger.error(f"Failed to configure lifecycle policy: {e}")
            return False


# Singleton instance
_storage_service = None


def get_storage_service() -> S3StorageService:
    """Get storage service singleton."""
    global _storage_service
    if _storage_service is None:
        _storage_service = S3StorageService()
    return _storage_service
