"""
Simple demo upload API.
Stores uploaded images under app/static/uploads and returns a URL.
"""
import os
import uuid
from datetime import datetime

from flask import request, jsonify, current_app
from flask_jwt_extended import jwt_required
from werkzeug.utils import secure_filename

from app.api import upload_bp


# Demo mode: allow common image formats; also accept any image/* mimetype.
ALLOWED_EXT = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.jfif', '.heic', '.heif'}


def _uploads_dir():
    root = current_app.root_path  # .../app
    return os.path.join(root, 'static', 'uploads')


@upload_bp.route('/image', methods=['POST'])
@jwt_required()
def upload_image():
    """
    Multipart form-data: file=<image>
    Returns: { url: "/static/uploads/xxx.png" }
    """
    if 'file' not in request.files:
        return jsonify({'code': 400, 'message': 'file is required'}), 400
    f = request.files['file']
    if not f or not f.filename:
        return jsonify({'code': 400, 'message': 'Invalid file'}), 400

    name = secure_filename(f.filename)
    _, ext = os.path.splitext(name.lower())
    mimetype = (getattr(f, 'mimetype', None) or '').lower()
    is_image_mime = mimetype.startswith('image/')
    if (ext not in ALLOWED_EXT) and (not is_image_mime):
        return jsonify({'code': 400, 'message': 'Unsupported image type'}), 400

    os.makedirs(_uploads_dir(), exist_ok=True)
    stamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    out_name = f'{stamp}_{uuid.uuid4().hex[:8]}{ext}'
    out_path = os.path.join(_uploads_dir(), out_name)
    f.save(out_path)

    url_path = f'/static/uploads/{out_name}'
    return jsonify({'code': 200, 'message': 'Uploaded', 'data': {'url': url_path}})

