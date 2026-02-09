from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    dob = db.Column(db.Date, nullable=False)
    mobile = db.Column(db.String(15), unique=True, nullable=False)
    email = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(128))
    
    # KYC/Verification fields
    pan_number = db.Column(db.String(10), unique=True, nullable=True)
    is_verified = db.Column(db.Boolean, default=False)
    profile_pic = db.Column(db.String(20), nullable=False, default='default.jpg')
    
    # Credix Proxy Lock Fields
    proxy_unlocked = db.Column(db.Boolean, default=False)
    proxy_limit = db.Column(db.Float, default=0.0)
    proxy_payment_mode = db.Column(db.String(20)) # 'Cash', 'EMI'
    
    transactions = db.relationship('Transaction', backref='user', lazy=True)
    
    # Activity Tracking
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    account_status = db.Column(db.String(20), default='Active') # Active, Blocked
    password_updated_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    contacts = db.relationship('ContactRequest', backref='user', lazy=True)
    activity_logs = db.relationship('UserLog', backref='user', lazy=True)

class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), default='Manager') # 'SuperAdmin', 'Manager'
    
    # For Audit
    logs = db.relationship('AuditLog', backref='admin', lazy=True)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    amount = db.Column(db.Float, nullable=False)
    fee = db.Column(db.Float, default=0.0)
    total_charged = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), default='INR')
    
    # Payment Details
    method = db.Column(db.String(50), nullable=False) # UPI, Debit Card, Net Banking
    merchant = db.Column(db.String(100)) # Receiver (e.g., Wallet, Amazon)
    bank_ref = db.Column(db.String(100)) # Bank Name or UPI ID used by user
    
    # State Management
    status = db.Column(db.String(20), default='Pending') # Pending, Completed, Failed, Refunded
    gateway_ref_id = db.Column(db.String(100), unique=True, nullable=True) # ID from Razorpay/Stripe
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class PaymentConfig(db.Model):
    """Stores system-wide payment settings managed by SuperAdmin"""
    id = db.Column(db.Integer, primary_key=True)
    key_name = db.Column(db.String(50), unique=True, nullable=False) # e.g. 'UPI_ID', 'RAZORPAY_KEY'
    key_value = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(200))
    is_secret = db.Column(db.Boolean, default=False) # If true, value masked in UI

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey('admin.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False) # e.g. 'Changed UPI ID'
    details = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class VirtualCard(db.Model):
    """Represents a simulated credit card for the user"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    bank_name = db.Column(db.String(50), nullable=False) # e.g. SBI, HDFC
    card_number = db.Column(db.String(20), nullable=False) # Masked/Encrypted
    card_type = db.Column(db.String(20), default='Classic') # Platinum, Gold, Classic
    cvv = db.Column(db.String(4), nullable=False) # Mock CVV
    expiry = db.Column(db.String(5), nullable=False) # MM/YY
    
    credit_limit = db.Column(db.Float, nullable=False)
    current_balance = db.Column(db.Float, nullable=False) # limit - used
    
    # Visuals
    card_network = db.Column(db.String(20), default='Visa') # Visa, MasterCard, RuPay
    
    status = db.Column(db.String(20), default='Active') # Active, Blocked
    payment_preference = db.Column(db.String(20), default='Full Payment') # 'Full Payment', 'EMI'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    proxy_transactions = db.relationship('ProxyTransaction', backref='card', lazy=True)

class ProxyTransaction(db.Model):
    """Simulated transactions made using Virtual Cards"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    card_id = db.Column(db.Integer, db.ForeignKey('virtual_card.id'), nullable=False)
    
    amount = db.Column(db.Float, nullable=False)
    merchant = db.Column(db.String(100), default='Simulated Merchant')
    status = db.Column(db.String(20), default='Pending') # Pending, Completed, Failed
    
    # Loan Logic
    is_loan = db.Column(db.Boolean, default=False)
    loan_tenure = db.Column(db.Integer, nullable=True) # Months
    interest_rate = db.Column(db.Float, nullable=True) # %
    monthly_emi = db.Column(db.Float, nullable=True)
    
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class UserLog(db.Model):
    """Tracks critical user activities like password changes"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False) # e.g. 'Password Updated', 'Login'
    details = db.Column(db.String(200))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class ContactRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True) # Linked if logged in
    name = db.Column(db.String(100), nullable=False)
    mobile = db.Column(db.String(15), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='New') # New, Contacted, Resolved
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
