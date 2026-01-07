"""
Configuration for the Flask app.
Use `mysql+pymysql://...` as the SQLAlchemy URL so the PyMySQL driver is used
instead of the legacy MySQLdb driver (which requires `mysqlclient`).
"""
import os
SECRET_KEY = os.environ.get('SECRET_KEY', 'demess-secret-key-2025')
SQLALCHEMY_DATABASE_URI = os.environ.get(
    'DATABASE_URL', 'mysql+pymysql://root:@localhost/demess_db'
)
SQLALCHEMY_TRACK_MODIFICATIONS = False
SQLALCHEMY_ENGINE_OPTIONS = {
    'pool_recycle': 299,
    'pool_pre_ping': True,
}