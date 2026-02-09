import uuid
import hashlib
import hmac
import time

class PaymentGateway:
    """
    Simulates a PCI-DSS compliant Payment Gateway (e.g., Razorpay, Stripe).
    Handles tokenization, order creation, and webhook signature verification.
    """
    
    def __init__(self, secret_key="mock_secret_key"):
        self.secret_key = secret_key

    def create_order(self, amount, currency="INR", receipt=None):
        """
        Simulates creating an order on the gateway.
        Returns a dict with gateway order ID.
        """
        # Simulate network delay
        # time.sleep(0.5) 
        
        # Generate a mock gateway ID
        gateway_id = f"pay_{uuid.uuid4().hex[:12]}"
        
        return {
            "id": gateway_id,
            "entity": "order",
            "amount": amount * 100, # Gateways usually take subunits (paisa/cents)
            "currency": currency,
            "receipt": receipt,
            "status": "created"
        }

    def verify_signature(self, data, signature):
        """
        Verifies the webhook signature using HMAC-SHA256.
        data: string payload from webhook
        signature: header signature
        """
        # In a real app, this would use the raw body and secret
        # For our mock, we'll assume a simple hash of the data + secret
        expected = hmac.new(
            self.secret_key.encode(), 
            data.encode(), 
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(expected, signature)

    def process_card_payment(self, card_token, amount):
        """
        Simulates processing a card transaction using a token.
        NEVER receives raw card details here in the backend.
        """
        if card_token == "tok_fail":
            return {"status": "failed", "error": "Card declined"}
            
        return {
            "status": "captured",
            "id": f"pay_{uuid.uuid4().hex}",
            "amount": amount,
            "method": "card"
        }

# Singleton instance
gateway = PaymentGateway()
