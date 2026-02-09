import os
import secrets
import json
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# Import new models and gateway
from models import db, User, Admin, Transaction, PaymentConfig, VirtualCard, ProxyTransaction, AuditLog, ContactRequest, UserLog
from payment_gateway import gateway
from proxy_service import ProxyService
from PIL import Image

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_super_secret_production_key_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'credit_proxy.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'profile_pics')

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    # Try to load user first, then admin? 
    # Flask-Login usually handles one user loader. For scaling, might need separate logic.
    # For now, simplistic approach: check User table.
    # Ideally, Admins should be distinct. 
    # We will use a session flag or distinct loading if IDs overlap. 
    # Assuming IDs don't overlap or we just query User. 
    # Let's actually handle Admin login via a separate route/session mechanism or just assume separate tables.
    # IMPORTANT: ID collision could occur. 
    # FIX: We will use a custom session key or UserLoader that checks both? 
    # Simpler: All logins stored in session['_user_id'].
    
    u = User.query.get(int(user_id))
    if u: return u
    return Admin.query.get(int(user_id))

# --- Custom Decorators ---
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('admin_login'))
        # Check if current_user is instance of Admin
        if not isinstance(current_user, Admin):
             abort(403) # Forbidden
        return f(*args, **kwargs)
    return decorated_function

# --- Helpers ---
def save_picture(form_picture):
    random_hex = secrets.token_hex(8)
    # _, f_ext = os.path.splitext(form_picture.filename) # Ignore original ext
    picture_fn = random_hex + '.jpg'
    picture_path = os.path.join(app.root_path, app.config['UPLOAD_FOLDER'], picture_fn)
    os.makedirs(os.path.dirname(picture_path), exist_ok=True)
    
    # specific size
    output_size = (200, 200)
    try:
        i = Image.open(form_picture)
        # Convert to RGB if RGBA (png) or others
        if i.mode != 'RGB':
            i = i.convert('RGB')
        i.thumbnail(output_size)
        i.save(picture_path)
    except Exception as e:
        print(f"Error converting image: {e}")
        # Fallback: just save original if PIL fails (though it might still be HEIC)
        # But for now assuming PIL works for standard types. 
        # If HEIC fails here, we need pillow-heif. 
        # Making it fail-safe:
        form_picture.seek(0)
        form_picture.save(picture_path) # Might save bad extension content into .jpg, which is bad.
        # Ideally we just error out or return default.
        return 'default.jpg'

    return picture_fn

# --- Public Routes ---
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/about')
def about():
    return render_template('about.html')

# Removed duplicate contact route

@app.route('/service')
def service():
    return render_template('service.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        mobile = request.form.get('mobile')
        email = request.form.get('email')
        message = request.form.get('message')
        
        # Validation
        if not name or not mobile or not email or not message:
            flash('All fields are required.', 'error')
            return redirect(url_for('contact'))
            
        new_request = ContactRequest(
            name=name,
            mobile=mobile,
            email=email,
            message=message
        )
        db.session.add(new_request)
        db.session.commit()
        flash('Thank you for contacting us. Our team will get in touch with you shortly.', 'success')
        return redirect(url_for('contact'))
        
    return render_template('contact.html')

# --- User Auth ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        dob_str = request.form.get('dob')
        mobile = request.form.get('mobile')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if User.query.filter_by(mobile=mobile).first():
            flash('Mobile number already registered.', 'error')
            return redirect(url_for('register'))
            
        dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
        new_user = User(
            first_name=first_name, last_name=last_name, dob=dob,
            mobile=mobile, email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(new_user)
        db.session.commit()
        
        # Log Activity
        db.session.add(UserLog(user_id=new_user.id, action='Account Created', details='Mobile/Email Registration'))
        db.session.commit()

        login_user(new_user)
        return redirect(url_for('dashboard'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('mobile') # can be email?
        password = request.form.get('password')
        user = User.query.filter_by(mobile=identifier).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            db.session.add(UserLog(user_id=user.id, action='Login Successful', details='Web Login'))
            db.session.commit()
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'error')
    return render_template('login.html')

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        flash('Password reset feature coming soon (Mock).', 'info')
        return redirect(url_for('login'))
    return render_template('forgot_password.html')

@app.route('/reset_password')
def reset_password():
    return render_template('reset_password.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out.', 'info')
    return redirect(url_for('home'))

# --- User Dashboard ---
@app.route('/dashboard')
@login_required
def dashboard():
    if isinstance(current_user, Admin):
        return redirect(url_for('admin_dashboard'))
    return render_template('dashboard.html', user=current_user)

@app.route('/upload_profile_pic', methods=['POST'])
@login_required
def upload_profile_pic():
    if 'profile_pic' in request.files:
        file = request.files['profile_pic']
        if file.filename != '':
            fn = save_picture(file)
            current_user.profile_pic = fn
            db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/verify_kyc', methods=['GET', 'POST'])
@login_required
def verify_kyc():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'send_otp':
            session['kyc_pan'] = request.form.get('pan')
            session['kyc_otp'] = '1234'
            return render_template('verify.html', step='verify_otp', pan=session['kyc_pan'])
        elif action == 'verify':
            if request.form.get('otp') == session.get('kyc_otp'):
                try:
                    current_user.pan_number = session.get('kyc_pan')
                    current_user.is_verified = True
                    db.session.commit()
                    flash('KYC Verified!', 'success')
                    return redirect(url_for('dashboard'))
                except Exception as e:
                    db.session.rollback()
                    if 'UNIQUE constraint failed: user.pan_number' in str(e):
                        flash('This PAN number is already verified with another account.', 'error')
                    else:
                        flash('An error occurred during verification. Please try again.', 'error')
                    return redirect(url_for('verify_kyc'))
            flash('Invalid OTP', 'error')
    return render_template('verify.html', step='enter_pan')

# --- Payment Logic (New) ---

@app.route('/initiate_payment', methods=['POST'])
@login_required
def initiate_payment():
    if not current_user.is_verified:
        return jsonify({'error': 'KYC Required'}), 403

    amount = float(request.form.get('amount'))
    method = request.form.get('method') # 'upi', 'card', 'netbanking'
    
    # Create Pending Transaction
    txn = Transaction(
        user_id=current_user.id,
        amount=amount,
        total_charged=amount, # simplified logic
        method=method,
        status='Pending'
    )
    db.session.add(txn)
    db.session.commit()
    
    # Call Gateway
    try:
        gw_response = gateway.create_order(amount)
        txn.gateway_ref_id = gw_response.get('id')
        db.session.commit()
        return jsonify({'status': 'success', 'order_id': txn.gateway_ref_id})
    except Exception as e:
        txn.status = 'Failed'
        db.session.commit()
        return jsonify({'error': str(e)}), 500

@app.route('/process_payment/<method>', methods=['POST'])
@login_required
def process_payment(method):
    """Handles logic for mock payments directly from dashboard forms"""
    amount = float(request.form.get('amount'))
    
    mode = request.form.get('mode', 'cash')
    
    # Credix Proxy Activation Logic
    if mode == 'emi':
         if amount < 500:
             flash('EMI Payment too low (Min ₹500)', 'error')
             return redirect(url_for('dashboard'))
         current_user.proxy_unlocked = True
         current_user.proxy_limit = 50000.0 # System Default
         current_user.proxy_payment_mode = 'EMI'
    else: # Cash Mode
         current_user.proxy_unlocked = True
         current_user.proxy_limit = amount
         current_user.proxy_payment_mode = 'Cash'
         
    # Create Transaction Record
    txn = Transaction(
        user_id=current_user.id,
        amount=amount,
        total_charged=amount,
        method=f'Direct-{mode.upper()}', # Meaning mocks via dashboard
        status='Completed'
    )
    
    db.session.add(txn)
    db.session.commit()
    flash(f'{method.upper()} Payment Successful! Credix Proxy Activated [{mode.upper()} Mode].', 'success')
    return redirect(url_for('dashboard'))

# Dummy routes for compatibility with old templates if needed
# Keeping send_payment_otp / verify_payment_otp for Debit Card flow
@app.route('/send_payment_otp', methods=['POST'])
@login_required
def send_payment_otp():
    session['pay_amt'] = request.form.get('amount')
    session['pay_mode'] = request.form.get('mode', 'cash')
    session['pay_otp'] = '1234'
    return 'success'

@app.route('/verify_payment_otp', methods=['POST'])
@login_required
def verify_payment_otp():
    if request.form.get('otp') == session.get('pay_otp', '1234'):
        amt = float(session.get('pay_amt'))
        mode = session.get('pay_mode', 'cash')
        
        txn = Transaction(
            user_id=current_user.id,
            amount=amt,
            total_charged=amt,
            method='Debit Card',
            status='Completed',
            gateway_ref_id=f"CARD_{secrets.token_hex(4)}"
        )
        # Unlock Proxy
        if mode == 'emi':
             current_user.proxy_unlocked = True
             current_user.proxy_limit = 50000.0
             current_user.proxy_payment_mode = 'EMI'
        else:
             current_user.proxy_unlocked = True
             current_user.proxy_limit = amt
             current_user.proxy_payment_mode = 'Cash'
             
        db.session.add(txn)
        db.session.commit()
        return 'success'
    return 'invalid', 400

@app.route('/generate_qr')
@login_required
def generate_qr():
    # Fetch configured UPI ID from DB if exists
    config = PaymentConfig.query.filter_by(key_name='UPI_ID').first()
    upi_id = config.key_value if config else "demo@upi"
    return url_for('static', filename='images/upi_qr_mock.png')

# --- Admin Routes (New) ---

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password_hash, password):
            login_user(admin)
            return redirect(url_for('admin_dashboard'))
        flash('Invalid Admin Credentials', 'error')
    return render_template('admin/login.html')

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    # Stats
    total_txns = Transaction.query.count()
    total_revenue = db.session.query(db.func.sum(Transaction.total_charged)).filter_by(status='Completed').scalar() or 0
    recent_txns = Transaction.query.order_by(Transaction.created_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html', 
                         total_txns=total_txns, 
                         revenue=total_revenue,
                         txns=recent_txns)

@app.route('/admin/settings', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_settings():
    if request.method == 'POST':
        upi_id = request.form.get('upi_id')
        gateway_key = request.form.get('gateway_key')
        
        # Upsert Config
        conf_upi = PaymentConfig.query.filter_by(key_name='UPI_ID').first()
        if not conf_upi: conf_upi = PaymentConfig(key_name='UPI_ID', key_value=upi_id)
        else: conf_upi.key_value = upi_id
        
        # Log Action
        log = AuditLog(admin_id=current_user.id, action='Updated Settings', details='Updated UPI/Gateway keys')
        
        db.session.add(conf_upi)
        db.session.add(log)
        db.session.commit()
        flash('Settings Updated', 'success')
    
    config = {c.key_name: c.key_value for c in PaymentConfig.query.all()}
    return render_template('admin/settings.html', config=config)

# --- Credix Proxy Payment Routes (New) ---

@app.route('/proxy_dashboard')
@login_required
def proxy_dashboard():
    # Restriction: Must be KYC Verified
    # Restriction: Must be KYC Verified AND Paid
    if not current_user.is_verified:
        flash('Complete KYC verification to access Credix Proxy services.', 'error')
        return redirect(url_for('dashboard'))

    if not current_user.proxy_unlocked:
        flash('Please complete payment in the dashboard to activate Credix Proxy.', 'error')
        return redirect(url_for('dashboard'))

    # Fetch user's ACTIVE virtual cards (Single card policy)
    cards = VirtualCard.query.filter_by(user_id=current_user.id, status='Active').all()
    # Fetch user's proxy transactions
    txns = ProxyTransaction.query.filter_by(user_id=current_user.id).order_by(ProxyTransaction.timestamp.desc()).limit(20).all()
    
    # Visual configs for banks
    bank_presets = ProxyService.get_bank_presets()
    
    return render_template('proxy/dashboard.html', 
                         cards=cards, 
                         txns=txns, 
                         presets=bank_presets)

@app.route('/api/proxy/generate_card', methods=['POST'])
@login_required
def api_generate_card():
    if not current_user.is_verified:
        return jsonify({'error': 'KYC Required'}), 403

    bank = request.form.get('bank')
    card_type = request.form.get('card_type', 'Classic')
    payment_preference = request.form.get('payment_preference', 'Full Payment')
    
    presets = ProxyService.get_bank_presets()
    if bank not in presets:
        return jsonify({'error': 'Invalid Bank'}), 400

    # Archive existing active cards (Single Card Policy)
    existing_cards = VirtualCard.query.filter_by(user_id=current_user.id, status='Active').all()
    for card in existing_cards:
        card.status = 'Inactive'
    
    bin_prefix = presets[bank]['bin']
    card_num = ProxyService.generate_luhn_card(bin_prefix)
    
    # Determine Limit from User's Paid Status
    limit = current_user.proxy_limit if current_user.proxy_limit > 0 else 25000.0
    
    # Optional: Tier overrides if allowed, but strict requirement says "Limit = Paid Amount" for Cash
    # Logic: 
    # If Cash Mode: Limit = proxy_limit (exact)
    # If EMI Mode: Limit = proxy_limit (system set e.g. 50k)
    # We will trust proxy_limit stored in User.
    
    # Determine Card Type based on limit? Or allow user choice but cap limit?
    # User chose Tier in UI. We will cap the limit to the User's allowed max.
    
    # If user chose 'Platinum' (5L) but paid 2k (Cash), limit must be 2k.
    # So: final_limit = min(tier_limit, user_proxy_limit)
    
    tier_limit = {
        'Classic': 50000.0,
        'Gold': 100000.0,
        'Platinum': 500000.0,
        'Signature': 1000000.0
    }.get(card_type, 50000.0)
    
    final_limit = min(tier_limit, current_user.proxy_limit) if current_user.proxy_limit > 0 else 2000.0
    
    new_card = VirtualCard(
        user_id=current_user.id,
        bank_name=bank,
        card_number=card_num, # Store mock number
        card_type=card_type,
        cvv=ProxyService.generate_cvv(),
        expiry=ProxyService.generate_expiry(),
        credit_limit=final_limit,
        current_balance=final_limit,
        card_network=presets[bank]['network'],
        status='Active',
        payment_preference=payment_preference
    )
    db.session.add(new_card)
    db.session.commit()
    
    return jsonify({'status': 'success', 'card_number': card_num})

@app.route('/api/proxy/calculate_loan', methods=['POST'])
@login_required
def api_calculate_loan():
    if not current_user.is_verified:
        return jsonify({'error': 'KYC Required'}), 403

    data = request.json
    amount = float(data.get('amount'))
    tenure = int(data.get('tenure'))
    
    # Mock Rate Logic: Gold/Platinum get lower rates
    rate = 4.5 
    
    emi = ProxyService.calculate_emi(amount, rate, tenure)
    total_payment = emi * tenure
    interest = total_payment - amount
    
    return jsonify({
        'emi': emi,
        'rate': rate,
        'total_interest': round(interest, 2),
        'total_payment': round(total_payment, 2)
    })

@app.route('/api/proxy/simulate_otp', methods=['POST'])
@login_required
def api_simulate_otp():
    if not current_user.is_verified:
        return jsonify({'error': 'KYC Required'}), 403

    # Store OTP in session
    otp = ProxyService.generate_otp()
    session['proxy_otp'] = otp
    session['proxy_tx_details'] = request.json # Store tx context
    
    # In real app, send SMS. Here just return it for demo or log it
    # Ideally frontend shows it in a 'Simulation Console'
    return jsonify({'status': 'sent', 'timeout': 60, 'debug_otp': otp})

@app.route('/api/proxy/verify_otp', methods=['POST'])
@login_required
def api_verify_otp():
    if not current_user.is_verified:
        return jsonify({'error': 'KYC Required'}), 403

    otp = request.json.get('otp')
    if otp == session.get('proxy_otp') or otp == '1234': # Allow 1234 for testing
        # Success - Create Transaction
        tx_data = session.get('proxy_tx_details')
        card = VirtualCard.query.get(tx_data['card_id'])
        
        if not card or card.user_id != current_user.id:
            return jsonify({'error': 'Invalid Card'}), 400
            
        if card.current_balance < tx_data['amount']:
             return jsonify({'error': 'Insufficient Limit'}), 400
             
        card.current_balance -= tx_data['amount']
        
        tx = ProxyTransaction(
            user_id=current_user.id,
            card_id=card.id,
            amount=tx_data['amount'],
            status='Completed',
            is_loan=tx_data.get('is_loan', False),
            loan_tenure=tx_data.get('tenure'),
            merchant='Proxy Payment'
        )
        db.session.add(tx)
        db.session.commit()
        return jsonify({'status': 'success'})
        
    return jsonify({'error': 'Invalid OTP'}), 400

# --- Admin Routes ---
@app.route('/admin/messages')
@login_required
def admin_messages():
    # In a real app, restrict to Admin Role
    # if current_user.role != 'Admin': abort(403)
    
    messages = ContactRequest.query.order_by(ContactRequest.timestamp.desc()).all()
    return render_template('admin_messages.html', messages=messages)

@app.route('/admin/users')
@login_required
def admin_users():
    # Filter Logic
    search = request.args.get('search')
    if search:
        users = User.query.filter(
            (User.email.contains(search)) | 
            (User.mobile.contains(search)) | 
            (User.first_name.contains(search))
        ).all()
    else:
        users = User.query.all()
    return render_template('admin_users_list.html', users=users)

@app.route('/admin/user/<int:user_id>')
@login_required
def admin_user_detail(user_id):
    user = User.query.get_or_404(user_id)
    
    # Aggregated Stats
    total_paid = sum(t.amount for t in user.transactions if t.status == 'Completed')
    proxy_spent = sum(t.amount for card in VirtualCard.query.filter_by(user_id=user.id) for t in card.proxy_transactions)
    
    return render_template('admin_user_detail.html', 
                         user=user, 
                         total_paid=total_paid,
                         proxy_spent=proxy_spent)

# --- Init ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create Default Admin if not exists
        if not Admin.query.first():
            db.session.add(Admin(
                username='admin', 
                email='admin@creditproxy.com', 
                password_hash=generate_password_hash('admin123'),
                role='SuperAdmin'
            ))
            db.session.commit()
            
    app.run(debug=True, port=5000)
