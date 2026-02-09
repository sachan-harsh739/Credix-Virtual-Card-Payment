from app import User

def test_register_page_loads(test_client):
    response = test_client.get('/register')
    assert response.status_code == 200
    assert b"Register" in response.data

def test_register_user(test_client):
    response = test_client.post('/register', data={
        'first_name': 'New',
        'last_name': 'Tester',
        'dob': '1990-01-01',
        'mobile': '9876543210',
        'email': 'new@example.com',
        'password': 'password123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    # Should redirect to dashboard or login? App redirects to dashboard.
    assert b"Dashboard" in response.data or b"Logout" in response.data

def test_login_page_loads(test_client):
    response = test_client.get('/login')
    assert response.status_code == 200
    assert b"Login" in response.data

def test_login_success(test_client, init_database):
    response = test_client.post('/login', data={
        'mobile': '1234567890',
        'password': 'password123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b"Dashboard" in response.data

def test_login_failure(test_client, init_database):
    response = test_client.post('/login', data={
        'mobile': '1234567890',
        'password': 'wrongpassword'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b"Invalid credentials" in response.data

def test_logout(test_client, init_database):
    # Login first
    test_client.post('/login', data={'mobile': '1234567890', 'password': 'password123'})
    
    # Then logout
    response = test_client.get('/logout', follow_redirects=True)
    assert response.status_code == 200
    assert b"Logged out" in response.data
