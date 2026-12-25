# core/cloudinary_config.py
"""
Cloudinary upload helper.
Wrapped in try/except so the site NEVER crashes if cloudinary is missing.
"""

import os

# ============================================================
# TRY TO IMPORT CLOUDINARY
# If it fails, uploads are disabled but the site still works.
# ============================================================
try:
    import cloudinary
    import cloudinary.uploader
    import cloudinary.api

    cloudinary.config(
        cloud_name=os.environ.get('CLOUDINARY_CLOUD_NAME', 'dx9l4j9s3'),
        api_key=os.environ.get('CLOUDINARY_API_KEY', '648562669932885'),
        api_secret=os.environ.get('CLOUDINARY_API_SECRET', 'd_SZUKtnx3CTSRMDCTGcGa1D5H4'),
        secure=True
    )
    CLOUDINARY_AVAILABLE = True
except ImportError:
    CLOUDINARY_AVAILABLE = False
    print("⚠️ WARNING: cloudinary not installed. Uploads will be disabled.")


def upload_to_cloudinary(file, folder='payments'):
    """
    Upload a file to Cloudinary and return dict with url + public_id + metadata.
    Returns None if cloudinary is unavailable or upload fails.
    """
    if not CLOUDINARY_AVAILABLE:
        print("❌ Cloudinary not available. Skipping upload.")
        return None

    try:
        result = cloudinary.uploader.upload(
            file,
            folder=folder,
            resource_type="auto",
            transformation=[
                {'width': 1200, 'height': 1200, 'crop': 'limit'},
                {'quality': 'auto:good'}
            ]
        )
        return {
            'url': result['secure_url'],
            'public_id': result['public_id'],
            'width': result.get('width', 0),
            'height': result.get('height', 0),
            'format': result.get('format', ''),
            'bytes': result.get('bytes', 0),
        }
    except Exception as e:
        print(f"❌ Cloudinary upload error: {e}")
        return None


def delete_from_cloudinary(public_id):
    """
    Delete a file from Cloudinary.
    Returns True if successful, False otherwise.
    """
    if not CLOUDINARY_AVAILABLE:
        print("❌ Cloudinary not available. Skipping delete.")
        return False

    try:
        result = cloudinary.uploader.destroy(public_id)
        return result.get('result') == 'ok'
    except Exception as e:
        print(f"❌ Cloudinary delete error: {e}")
        return False