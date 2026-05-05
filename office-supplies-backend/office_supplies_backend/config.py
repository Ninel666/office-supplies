"""
Configuration Settings
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / '.env')


class Config:
    # Flask settings
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    
    # MySQL database
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'mysql+pymysql://root:password@localhost:3306/office_supplies_db?charset=utf8mb4'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = True
    
    # Redis
    REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/0'
    
    # JWT
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-change-in-production'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
    
    # Pagination
    ITEMS_PER_PAGE = 20

    # Password reset (token in Redis). If True, forgot-password API returns token in JSON (demo/no SMTP).
    PASSWORD_RESET_TOKEN_TTL = int(os.environ.get('PASSWORD_RESET_TOKEN_TTL', '3600'))
    EXPOSE_PASSWORD_RESET_TOKEN = os.environ.get('EXPOSE_PASSWORD_RESET_TOKEN', 'true').lower() == 'true'

    # Supplier registration (invite-based)
    SUPPLIER_INVITE_CODE = os.environ.get('SUPPLIER_INVITE_CODE', 'SUPPLIER-DEMO-2026')


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SQLALCHEMY_ECHO = False
    EXPOSE_PASSWORD_RESET_TOKEN = os.environ.get('EXPOSE_PASSWORD_RESET_TOKEN', 'false').lower() == 'true'


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
