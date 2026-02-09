def test_home_page(test_client):
    response = test_client.get('/')
    assert response.status_code == 200
    assert b"Welcome" in response.data or b"CreditProxy" in response.data

def test_about_page(test_client):
    response = test_client.get('/about')
    assert response.status_code == 200

def test_contact_page(test_client):
    response = test_client.get('/contact')
    assert response.status_code == 200

def test_service_page(test_client):
    response = test_client.get('/service')
    assert response.status_code == 200
