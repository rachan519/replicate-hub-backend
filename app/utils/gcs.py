from google.cloud import storage
from google.cloud.exceptions import NotFound, Forbidden
from typing import Optional, Dict, Any, List
import uuid
import mimetypes
from datetime import datetime, timedelta
import json

from app.config import get_settings

settings = get_settings()


class GCSService:
    """Service for handling file uploads to Google Cloud Storage"""
    
    def __init__(self):
        self.bucket_name = settings.gcs_bucket_name
        self.project_id = settings.gcs_project_id
        
        # Initialize Google Cloud Storage client
        if settings.gcs_use_adc:
            # Use Application Default Credentials (recommended for production)
            self.storage_client = storage.Client()
        else:
            # Use service account JSON file
            self.storage_client = storage.Client.from_service_account_json(
                settings.gcs_credentials_file
            )
        
        self.bucket = self.storage_client.bucket(self.bucket_name)
    
    async def upload_file(
        self, 
        file_content: bytes, 
        file_name: str, 
        content_type: Optional[str] = None,
        folder: str = "uploads"
    ) -> Dict[str, str]:
        """
        Upload file to Google Cloud Storage
        
        Args:
            file_content: File content as bytes
            file_name: Original file name
            content_type: MIME type of the file
            folder: GCS folder/prefix
            
        Returns:
            Dict with file info (url, key, etc.)
        """
        try:
            # Generate unique file key
            file_extension = file_name.split('.')[-1] if '.' in file_name else ''
            unique_filename = f"{uuid.uuid4()}.{file_extension}" if file_extension else str(uuid.uuid4())
            blob_name = f"{folder}/{unique_filename}"
            
            # Create blob object
            blob = self.bucket.blob(blob_name)
            
            # Detect content type if not provided
            if not content_type:
                content_type, _ = mimetypes.guess_type(file_name)
                if not content_type:
                    content_type = 'application/octet-stream'
            
            # Set metadata
            blob.metadata = {
                'original_filename': file_name,
                'upload_timestamp': datetime.utcnow().isoformat()
            }
            
            # Upload to GCS
            blob.upload_from_string(
                file_content,
                content_type=content_type
            )
            
            # Generate public URL
            public_url = f"https://storage.googleapis.com/{self.bucket_name}/{blob_name}"
            
            return {
                "url": public_url,
                "key": blob_name,
                "bucket": self.bucket_name,
                "content_type": content_type,
                "size": len(file_content)
            }
            
        except Exception as e:
            raise Exception(f"Failed to upload file: {e}")
    
    async def delete_file(self, blob_name: str) -> bool:
        """
        Delete file from Google Cloud Storage
        
        Args:
            blob_name: GCS blob name
            
        Returns:
            True if successful
        """
        try:
            blob = self.bucket.blob(blob_name)
            blob.delete()
            return True
        except NotFound:
            print(f"File {blob_name} not found")
            return False
        except Exception as e:
            print(f"Failed to delete file {blob_name}: {e}")
            return False
    
    async def generate_signed_url(
        self, 
        blob_name: str, 
        expiration: int = 3600,
        method: str = "GET"
    ) -> str:
        """
        Generate signed URL for file access
        
        Args:
            blob_name: GCS blob name
            expiration: URL expiration time in seconds
            method: HTTP method (GET, PUT, POST)
            
        Returns:
            Signed URL
        """
        try:
            blob = self.bucket.blob(blob_name)
            
            if method == "GET":
                url = blob.generate_signed_url(
                    version="v4",
                    expiration=datetime.utcnow() + timedelta(seconds=expiration),
                    method="GET"
                )
            elif method == "PUT":
                url = blob.generate_signed_url(
                    version="v4",
                    expiration=datetime.utcnow() + timedelta(seconds=expiration),
                    method="PUT",
                    content_type="application/octet-stream"
                )
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            return url
        except Exception as e:
            raise Exception(f"Failed to generate signed URL: {e}")
    
    async def get_file_info(self, blob_name: str) -> Optional[Dict[str, Any]]:
        """
        Get file metadata
        
        Args:
            blob_name: GCS blob name
            
        Returns:
            File metadata dict or None if not found
        """
        try:
            blob = self.bucket.blob(blob_name)
            blob.reload()  # Fetch latest metadata
            
            return {
                "key": blob_name,
                "size": blob.size,
                "content_type": blob.content_type,
                "last_modified": blob.updated,
                "metadata": blob.metadata or {}
            }
        except NotFound:
            return None
        except Exception as e:
            raise Exception(f"Failed to get file info: {e}")
    
    async def list_files(self, prefix: str = "", max_results: int = 1000) -> List[Dict[str, Any]]:
        """
        List files in bucket with optional prefix
        
        Args:
            prefix: GCS blob prefix to filter
            max_results: Maximum number of files to return
            
        Returns:
            List of file info dicts
        """
        try:
            blobs = self.storage_client.list_blobs(
                self.bucket_name,
                prefix=prefix,
                max_results=max_results
            )
            
            files = []
            for blob in blobs:
                files.append({
                    "key": blob.name,
                    "size": blob.size,
                    "last_modified": blob.updated,
                    "etag": blob.etag
                })
            
            return files
        except Exception as e:
            raise Exception(f"Failed to list files: {e}")


# Global instance
gcs_service = GCSService() 