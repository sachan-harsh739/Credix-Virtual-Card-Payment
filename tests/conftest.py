import pytest
import sys
import os
import datetime

# Add application root to path so we can import app
sys.path.append(os.path.abspath(os.path.dirname(os.path.dirname(__file__))))

from app import app, db, User

@pytest.fixture
def test_client():
    # Configure app for testing
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:' # Use in-memory DB
    app.config['WTF_CSRF_ENABLED'] = False # Disable CSRF for easier testing

    # Create context
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.session.remove()
            db.drop_all()

@pytest.fixture
def init_database(test_client):
    # Create a dummy user for login tests
    user = User(
        first_name='Test',
        last_name='User',
        email='test@example.com',
        mobile='1234567890',
        dob=datetime.date(2000, 1, 1),
        password_hash='pbkdf2:sha256:260000$dummyhash' 
    )
    # Manually setting password hash or using the generating function if importable
    from werkzeug.security import generate_password_hash
    user.password_hash = generate_password_hash('password123')
    
    db.session.add(user)
    db.session.commit()
    
    yield db
