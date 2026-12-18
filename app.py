import json
import os
import random
import string
import uuid
from datetime import datetime, timezone
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from sqlalchemy import text
from werkzeug.utils import secure_filename

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from models import db, User, House, Lease, MaintenanceIssue, SupportTicket, Payment

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or 'andrade-housing-dev-secret-key-2026'

# Configure Database
db_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'database.db')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Configure Uploads
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024  # 32 MB max request size

# Initialize DB
db.init_app(app)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Create and Seed Database
with app.app_context():
    db.create_all()

    if db.engine.url.drivername == 'sqlite':
        with db.engine.begin() as conn:
            existing_columns = [row[1] for row in conn.execute(text('PRAGMA table_info(houses)'))]
            if 'image_filenames' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN image_filenames TEXT NOT NULL DEFAULT '[\"default_house.jpg\"]'"))
            if 'unit_type' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN unit_type VARCHAR(32) NOT NULL DEFAULT 'other'"))
            if 'total_units' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN total_units INTEGER NOT NULL DEFAULT 1"))
            if 'available_units' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN available_units INTEGER NOT NULL DEFAULT 1"))
            
            # Location Parameters migrations
            if 'country' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN country VARCHAR(64) NOT NULL DEFAULT 'Kenya'"))
            if 'county' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN county VARCHAR(64) NULL"))
            if 'subcounty' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN subcounty VARCHAR(64) NULL"))
            if 'specific_location' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN specific_location VARCHAR(256) NULL"))
            if 'latitude' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN latitude FLOAT NULL"))
            if 'longitude' not in existing_columns:
                conn.execute(text("ALTER TABLE houses ADD COLUMN longitude FLOAT NULL"))
                
            existing_user_columns = [row[1] for row in conn.execute(text('PRAGMA table_info(users)'))]
            if 'phone_number' not in existing_user_columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN phone_number VARCHAR(20) NULL"))

    # Create UPLOAD_FOLDER if not exists
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    # Backfill unit counts and active Lease rows for any legacy occupied houses
    legacy_changed = False
    for existing_house in House.query.all():
        if existing_house.total_units is None or existing_house.total_units < 1:
            existing_house.total_units = 1
            legacy_changed = True
        if existing_house.status == 'occupied' and existing_house.total_units == 1 and existing_house.available_units == 1:
            existing_house.available_units = 0
            legacy_changed = True
        if existing_house.tenant_id:
            active_lease = Lease.query.filter_by(
                house_id=existing_house.id,
                tenant_id=existing_house.tenant_id,
                status='active'
            ).first()
            if not active_lease:
                db.session.add(Lease(
                    house_id=existing_house.id,
                    tenant_id=existing_house.tenant_id,
                    unit_label='Unit 1',
                    status='active'
                ))
                legacy_changed = True
    if legacy_changed:
        db.session.commit()
    
    # Seed default Admin account if not present
    admin_user = User.query.filter_by(role='admin').first()
    if not admin_user:
        admin = User(
            username='admin',
            email='admin@andrade.com',
            role='admin'
        )
        admin.set_password('admin123')
        db.session.add(admin)
        
        # Seed some initial Caretakers, Landlords, and Tenants for testing
        landlord = User(username='BonnyLandlord', email='bonny@landlord.com', role='landlord')
        landlord.set_password('landlord123')
        db.session.add(landlord)

        caretaker1 = User(username='CaretakerSam', email='sam@caretaker.com', role='caretaker')
        caretaker1.set_password('caretaker123')
        db.session.add(caretaker1)

        caretaker2 = User(username='CaretakerAlex', email='alex@caretaker.com', role='caretaker')
        caretaker2.set_password('caretaker123')
        db.session.add(caretaker2)

        tenant = User(username='TenantGrace', email='grace@tenant.com', role='tenant')
        tenant.set_password('tenant123')
        db.session.add(tenant)
        
        db.session.commit()
        
        # Seed Mock Properties assigned to landlord and caretakers
        house1 = House(
            landlord_id=landlord.id,
            caretaker_id=caretaker1.id,
            house_name="Bonny's Penthouse Suite",
            price=45000.0,
            status='vacant',
            payment_type='till',
            mpesa_till_number='8899120',
            country='Kenya',
            county='Nairobi',
            subcounty='Westlands',
            specific_location='Muthithi Road, Penthouse Floor',
            latitude=-1.2678,
            longitude=36.8118
        )
        
        house2 = House(
            landlord_id=landlord.id,
            caretaker_id=caretaker2.id,
            house_name="Andrade Suburbs Villa",
            price=32000.0,
            status='vacant',
            payment_type='paybill',
            mpesa_paybill_business_no='247247',
            mpesa_paybill_account_no='ANDRADE-SUB-',
            country='Kenya',
            county='Kiambu',
            subcounty='Ruiru',
            specific_location='Tatu City, Block 12',
            latitude=-1.1542,
            longitude=36.9632
        )
        
        house3 = House(
            landlord_id=landlord.id,
            caretaker_id=caretaker1.id,
            house_name="Apex Heights Studio Room 4B",
            price=18000.0,
            status='vacant',
            payment_type='till',
            mpesa_till_number='543210',
            country='Kenya',
            county='Nairobi',
            subcounty='Dagoretti North',
            specific_location='Kawangware, Phase 2',
            latitude=-1.2841,
            longitude=36.7513
        )
        
        db.session.add_all([house1, house2, house3])
        db.session.commit()

# --- Security / Middleware & Shared Helpers ---
ROLE_DASHBOARD_ENDPOINTS = {
    'admin': 'admin_dashboard',
    'landlord': 'landlord_dashboard',
    'caretaker': 'caretaker_dashboard',
    'tenant': 'tenant_my_house',
}


def get_dashboard_url(role=None):
    """Return the dashboard URL for a given user role."""
    endpoint = ROLE_DASHBOARD_ENDPOINTS.get(role or session.get('role'))
    return url_for(endpoint) if endpoint else url_for('index')


@app.context_processor
def inject_navigation_helpers():
    return {'dashboard_url': get_dashboard_url}


def login_required(role_required=None):
    """Protect routes by authentication and optional role(s)."""
    if isinstance(role_required, str):
        allowed_roles = {role_required}
    elif role_required is not None:
        allowed_roles = set(role_required)
    else:
        allowed_roles = None

    def decorator(f):
        @wraps(f)
        def wrap(*args, **kwargs):
            wants_json = request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            if 'user_id' not in session:
                if wants_json:
                    return jsonify({'success': False, 'message': 'Please log in to continue.'}), 401
                flash('Please log in to access this page.', 'error')
                return redirect(url_for('auth_login'))
            if allowed_roles and session.get('role') not in allowed_roles:
                if wants_json:
                    return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403
                flash('Unauthorized access.', 'error')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return wrap
    return decorator


def get_tenant_active_leases(tenant_id):
    """Return active Lease rows for a tenant, ensuring legacy House.tenant_id links are included."""
    leases = Lease.query.filter_by(tenant_id=tenant_id, status='active').order_by(Lease.started_at.desc()).all()
    leased_house_ids = {l.house_id for l in leases}
    legacy_houses = House.query.filter_by(tenant_id=tenant_id).all()
    created = False
    for h in legacy_houses:
        if h.id not in leased_house_ids:
            lease = Lease(house_id=h.id, tenant_id=tenant_id, unit_label='Unit 1', status='active')
            db.session.add(lease)
            leases.append(lease)
            created = True
    if created:
        db.session.commit()
    return leases


def get_overdue_houses(houses):
    """Return active tenancy entries with no completed payment in the current calendar month."""
    today = datetime.now(timezone.utc).replace(tzinfo=None)
    start_of_month = datetime(today.year, today.month, 1)
    overdue = []
    for h in houses:
        active_leases = [l for l in h.leases if l.status == 'active']
        if active_leases:
            for lease in active_leases:
                current_month_payment = Payment.query.filter(
                    Payment.house_id == h.id,
                    Payment.tenant_id == lease.tenant_id,
                    Payment.status == 'completed',
                    Payment.payment_date >= start_of_month
                ).first()
                if not current_month_payment:
                    overdue.append({'house': h, 'tenant': lease.tenant, 'unit_label': lease.unit_label})
        elif h.status == 'occupied' and h.tenant_id:
            current_month_payment = Payment.query.filter(
                Payment.house_id == h.id,
                Payment.tenant_id == h.tenant_id,
                Payment.status == 'completed',
                Payment.payment_date >= start_of_month
            ).first()
            if not current_month_payment:
                overdue.append({'house': h, 'tenant': h.tenant, 'unit_label': 'Unit 1'})
    return overdue


@app.errorhandler(413)
def request_entity_too_large(_error):
    flash('Uploaded files are too large. Maximum total upload size is 32 MB.', 'error')
    return redirect(request.referrer or url_for('index'))


@app.errorhandler(404)
def page_not_found(_error):
    if request.is_json:
        return jsonify({'success': False, 'message': 'Resource not found.'}), 404
    flash('The requested page or record was not found.', 'warning')
    return redirect(url_for('index'))


# --- Routes ---

# Home / Index Page
@app.route('/')
def index():
    # Show properties that still have at least one available unit
    vacant_houses = House.query.filter(House.available_units > 0).all()
    return render_template('index.html', houses=vacant_houses)


# --- Authentication ---

@app.route('/auth/register', methods=['GET', 'POST'])
def auth_register():
    if 'user_id' in session:
        return redirect(get_dashboard_url())

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone_number = request.form.get('phone_number', '').strip()
        role = request.form.get('role', '').strip()
        password = request.form.get('password', '')

        if not username or not email or not phone_number or not password:
            flash('Please fill in all required fields.', 'error')
            return redirect(url_for('auth_register'))

        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return redirect(url_for('auth_register'))

        if role not in ('tenant', 'landlord'):
            flash('Invalid account type selected.', 'error')
            return redirect(url_for('auth_register'))

        if User.query.filter_by(username=username).first():
            flash('Username is already taken.', 'error')
            return redirect(url_for('auth_register'))

        if User.query.filter_by(email=email).first():
            flash('Email is already registered.', 'error')
            return redirect(url_for('auth_register'))

        new_user = User(username=username, email=email, phone_number=phone_number, role=role)
        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()

        flash('Account registered successfully! Please log in.', 'success')
        return redirect(url_for('auth_login'))

    return render_template('auth/register.html')


@app.route('/auth/login', methods=['GET', 'POST'])
def auth_login():
    if 'user_id' in session:
        return redirect(get_dashboard_url())

    if request.method == 'POST':
        username_or_email = request.form.get('username_or_email', '').strip()
        password = request.form.get('password', '')

        if not username_or_email or not password:
            flash('Please enter your username/email and password.', 'error')
            return render_template('auth/login.html')

        user = User.query.filter(
            (User.username == username_or_email) | (User.email == username_or_email.lower())
        ).first()

        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role

            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(get_dashboard_url(user.role))
        else:
            flash('Invalid username/email or password.', 'error')

    return render_template('auth/login.html')


@app.route('/auth/logout')
def auth_logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))


# --- Tenant Services Portal ---

@app.route('/tenant/explore')
def tenant_explore():
    search_query = request.args.get('search', '').strip()
    price_max = request.args.get('price_max', '').strip()
    status_filter = request.args.get('status', 'all')
    
    # Location Filters
    country_filter = request.args.get('country', 'all').strip()
    county_filter = request.args.get('county', 'all').strip()
    subcounty_filter = request.args.get('subcounty', 'all').strip()
    area_filter = request.args.get('area', 'all').strip()
    
    query = House.query
    
    if search_query:
        query = query.filter(House.house_name.ilike(f'%{search_query}%'))
        
    if price_max:
        try:
            query = query.filter(House.price <= float(price_max))
        except ValueError:
            pass
            
    if status_filter == 'vacant':
        query = query.filter(House.available_units > 0)
    elif status_filter == 'occupied':
        query = query.filter(House.available_units <= 0)
        
    # Apply Location Filters
    if country_filter and country_filter != 'all':
        query = query.filter(House.country == country_filter)
    if county_filter and county_filter != 'all':
        query = query.filter(House.county == county_filter)
    if subcounty_filter and subcounty_filter != 'all':
        query = query.filter(House.subcounty == subcounty_filter)
    if area_filter and area_filter != 'all':
        query = query.filter(House.specific_location == area_filter)
        
    houses = query.all()
    return render_template(
        'tenant/explore.html',
        houses=houses,
        search_query=search_query,
        price_max=price_max,
        status_filter=status_filter
    )


@app.route('/api/locations')
def api_locations():
    houses = House.query.all()
    hierarchy = {}
    for h in houses:
        country = h.country.strip() if h.country else 'Kenya'
        county = h.county.strip() if h.county else ''
        subcounty = h.subcounty.strip() if h.subcounty else ''
        area = h.specific_location.strip() if h.specific_location else ''
        
        if not country:
            continue
            
        if country not in hierarchy:
            hierarchy[country] = {}
            
        if county:
            if county not in hierarchy[country]:
                hierarchy[country][county] = {}
                
            if subcounty:
                if subcounty not in hierarchy[country][county]:
                    hierarchy[country][county][subcounty] = []
                    
                if area and area not in hierarchy[country][county][subcounty]:
                    hierarchy[country][county][subcounty].append(area)
                    
    return jsonify(hierarchy)


@app.route('/tenant/house-detail/<int:house_id>')
def tenant_house_detail(house_id):
    house = db.get_or_404(House, house_id)
    tenant_lease = None
    if session.get('user_id') and session.get('role') == 'tenant':
        tenant_lease = Lease.query.filter_by(
            house_id=house.id,
            tenant_id=session['user_id'],
            status='active'
        ).first()
    return render_template('tenant/house-detail.html', house=house, tenant_lease=tenant_lease)


def generate_mpesa_code():
    chars = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(random.choices(chars, k=10))
        if not Payment.query.filter_by(transaction_code=code).first():
            return code


def _sync_house_occupancy(house):
    """Ensure house.available_units and house.status stay consistent."""
    total = max(1, house.total_units or 1)
    house.total_units = total
    house.available_units = max(0, min(total, house.available_units if house.available_units is not None else total))
    house.status = 'vacant' if house.available_units > 0 else 'occupied'


def _next_unit_label(house):
    existing_labels = {l.unit_label for l in house.leases if l.status == 'active'}
    idx = 1
    while f'Unit {idx}' in existing_labels:
        idx += 1
    return f'Unit {idx}'


def _process_rent_payment(house, tenant_id, tx_code, phone_number, payment_type):
    """Validate an M-Pesa transaction code, allocate one unit if needed, and record Payment."""
    if len(tx_code) != 10 or not tx_code.isalnum():
        return None, 'Invalid transaction code. Must be 10 alphanumeric characters.'

    if Payment.query.filter_by(transaction_code=tx_code).first():
        return None, 'This M-Pesa transaction code has already been used.'

    existing_lease = Lease.query.filter_by(
        house_id=house.id,
        tenant_id=tenant_id,
        status='active'
    ).first()
    has_existing_tenancy = existing_lease is not None or house.tenant_id == tenant_id

    if not has_existing_tenancy and (house.available_units or 0) <= 0:
        return None, 'All units in this property are currently occupied.'

    if not phone_number:
        user = db.session.get(User, tenant_id)
        phone_number = user.phone_number or '' if user else ''

    if not has_existing_tenancy:
        house.available_units = max(0, (house.available_units or 0) - 1)
        new_lease = Lease(
            house_id=house.id,
            tenant_id=tenant_id,
            unit_label=_next_unit_label(house),
            status='active'
        )
        db.session.add(new_lease)
        if house.total_units == 1:
            house.tenant_id = tenant_id
        _sync_house_occupancy(house)

    new_payment = Payment(
        house_id=house.id,
        tenant_id=tenant_id,
        amount=house.price,
        status='completed',
        phone_number=phone_number,
        transaction_code=tx_code,
        payment_type=payment_type or house.payment_type or 'till'
    )
    db.session.add(new_payment)
    db.session.commit()
    return new_payment, None


@app.route('/tenant/pay-rent/<int:house_id>', methods=['GET', 'POST'])
@login_required('tenant')
def tenant_pay_rent(house_id):
    house = db.get_or_404(House, house_id)

    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        if 'mpesa_code' not in data:
            return jsonify({'success': False, 'message': 'M-Pesa transaction code is required.'}), 400

        tx_code = data['mpesa_code'].strip().upper()
        phone_number = data.get('phone_number', '').strip() or request.form.get('phone_number', '').strip()

        new_payment, error = _process_rent_payment(
            house, session['user_id'], tx_code, phone_number, house.payment_type or 'till'
        )
        if error:
            return jsonify({'success': False, 'message': error}), 400

        return jsonify({
            'success': True,
            'payment_id': new_payment.id,
            'message': 'Payment verified. Tenancy initialized!'
        })

    existing_lease = Lease.query.filter_by(
        house_id=house.id,
        tenant_id=session['user_id'],
        status='active'
    ).first()
    if (house.available_units or 0) <= 0 and not existing_lease and house.tenant_id != session['user_id']:
        flash('All units in this property are currently occupied.', 'error')
        return redirect(url_for('tenant_house_detail', house_id=house_id))

    user = db.session.get(User, session['user_id'])
    user_phone = user.phone_number or '' if user else ''
    return render_template('tenant/pay-rent.html', house=house, user_phone=user_phone)


@app.route('/tenant/pay-rent-manual/<int:house_id>', methods=['POST'])
@login_required('tenant')
def tenant_pay_rent_manual(house_id):
    house = db.get_or_404(House, house_id)
    tx_code = request.form.get('transaction_code', '').strip().upper()
    phone_number = request.form.get('phone_number', '').strip()

    new_payment, error = _process_rent_payment(
        house, session['user_id'], tx_code, phone_number, 'paybill'
    )
    if error:
        flash(error, 'error')
        existing_lease = Lease.query.filter_by(house_id=house.id, tenant_id=session['user_id'], status='active').first()
        if (house.available_units or 0) <= 0 and not existing_lease and house.tenant_id != session['user_id']:
            return redirect(url_for('tenant_explore'))
        return redirect(url_for('tenant_pay_rent', house_id=house_id))

    flash(f'M-Pesa Transaction {tx_code} Verified! Tenancy initialized.', 'success')
    return redirect(url_for('view_receipt', payment_id=new_payment.id))


@app.route('/tenant/receipt/<int:payment_id>')
@login_required()
def view_receipt(payment_id):
    payment = db.get_or_404(Payment, payment_id)
    user_id = session['user_id']
    role = session['role']
    
    is_authorized = False
    if role == 'admin':
        is_authorized = True
    elif role == 'tenant' and payment.tenant_id == user_id:
        is_authorized = True
    elif role == 'landlord' and payment.house.landlord_id == user_id:
        is_authorized = True
    elif role == 'caretaker' and payment.house.caretaker_id == user_id:
        is_authorized = True
        
    if not is_authorized:
        flash('Unauthorized access to receipt.', 'error')
        return redirect(url_for('index'))
        
    return render_template('tenant/receipt.html', payment=payment)


@app.route('/tenant/my-house')
@login_required('tenant')
def tenant_my_house():
    leases = get_tenant_active_leases(session['user_id'])
    houses = [l.house for l in leases]
    house = houses[0] if houses else None
    issues = []
    payments = []
    if leases:
        issues = MaintenanceIssue.query.filter_by(tenant_id=session['user_id']).order_by(MaintenanceIssue.timestamp.desc()).all()
        payments = Payment.query.filter_by(tenant_id=session['user_id']).order_by(Payment.payment_date.desc()).all()
    return render_template('tenant/my-house.html', house=house, houses=houses, leases=leases, issues=issues, payments=payments)


@app.route('/tenant/report-issue', methods=['GET', 'POST'])
@login_required('tenant')
def tenant_report_issue():
    leases = get_tenant_active_leases(session['user_id'])
    houses = [l.house for l in leases]
    house = houses[0] if houses else None

    if request.method == 'POST':
        if not houses:
            flash('No active tenancy found.', 'error')
            return redirect(url_for('tenant_my_house'))

        selected_house_id = request.form.get('house_id', type=int)
        target_house = next((h for h in houses if h.id == selected_house_id), house) if selected_house_id else house
        if not target_house:
            flash('Invalid property selected for maintenance ticket.', 'error')
            return redirect(url_for('tenant_report_issue'))

        text_content = request.form.get('text_content', '').strip()
        if not text_content:
            flash('Please describe the maintenance issue.', 'error')
            return redirect(url_for('tenant_report_issue'))

        new_issue = MaintenanceIssue(
            tenant_id=session['user_id'],
            house_id=target_house.id,
            text_content=text_content,
            tracking_status='pending'
        )
        db.session.add(new_issue)
        db.session.commit()

        flash('Maintenance ticket submitted successfully to Caretaker!', 'success')
        return redirect(url_for('tenant_my_house'))

    return render_template('tenant/report-issue.html', house=house, houses=houses)


# --- Landlord Operational Modules ---

@app.route('/landlord/dashboard')
@login_required('landlord')
def landlord_dashboard():
    houses = House.query.filter_by(landlord_id=session['user_id']).all()

    total_units_count = sum(max(1, h.total_units or 1) for h in houses)
    occupied_units_count = sum(h.occupied_units for h in houses)
    total_revenue = sum(h.price * h.occupied_units for h in houses)

    tickets = SupportTicket.query.filter_by(landlord_id=session['user_id']).all()

    house_ids = [h.id for h in houses]
    payments = Payment.query.filter(Payment.house_id.in_(house_ids)).order_by(Payment.payment_date.desc()).all() if house_ids else []

    overdue_houses = get_overdue_houses(houses)

    return render_template(
        'landlord/dashboard.html',
        houses=houses,
        total_units_count=total_units_count,
        occupied_units_count=occupied_units_count,
        total_revenue=total_revenue,
        support_tickets=tickets,
        payments=payments,
        overdue_houses=overdue_houses
    )


@app.route('/landlord/manage-houses', methods=['GET', 'POST'])
@app.route('/landlord/manage-houses/<int:house_id>', methods=['GET', 'POST'])
@login_required('landlord')
def landlord_manage_houses(house_id=None):
    house = None
    if house_id:
        house = db.get_or_404(House, house_id)
        if house.landlord_id != session['user_id']:
            flash('Unauthorized access to edit this property.', 'error')
            return redirect(url_for('landlord_dashboard'))

    caretakers = User.query.filter_by(role='caretaker').all()

    if request.method == 'POST':
        house_name = request.form.get('house_name', '').strip()
        if not house_name:
            flash('Property name is required.', 'error')
            return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)

        try:
            price = float(request.form.get('price', ''))
            if price <= 0:
                raise ValueError('Price must be positive')
        except (TypeError, ValueError):
            flash('Please enter a valid positive monthly rental price.', 'error')
            return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)

        try:
            total_units = int(request.form.get('total_units', 1))
            if total_units < 1 or total_units > 500:
                raise ValueError('Units out of range')
        except (TypeError, ValueError):
            flash('Number of units must be a whole number between 1 and 500.', 'error')
            return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)

        caretaker_id_raw = request.form.get('caretaker_id', '').strip()
        caretaker_id = None
        if caretaker_id_raw:
            try:
                parsed_caretaker_id = int(caretaker_id_raw)
                valid_caretaker = db.session.get(User, parsed_caretaker_id)
                if valid_caretaker and (valid_caretaker.id == session['user_id'] or valid_caretaker.role == 'caretaker'):
                    caretaker_id = valid_caretaker.id
                else:
                    flash('Selected caretaker is invalid.', 'error')
                    return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)
            except ValueError:
                flash('Invalid caretaker selection.', 'error')
                return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)

        payment_type = request.form.get('payment_type', 'till').strip()
        if payment_type not in ('till', 'paybill'):
            flash('Invalid payment method selected.', 'error')
            return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)

        unit_type = request.form.get('unit_type', 'other').strip()
        unit_type_other = request.form.get('unit_type_other', '').strip()
        if unit_type == 'other' and unit_type_other:
            unit_type = unit_type_other

        # Financial Details
        mpesa_till_number = request.form.get('mpesa_till_number', '').strip()
        mpesa_paybill_business_no = request.form.get('mpesa_paybill_business_no', '').strip()
        mpesa_paybill_account_no = request.form.get('mpesa_paybill_account_no', '').strip()

        if payment_type == 'till' and not mpesa_till_number:
            flash('Please provide an M-Pesa Till Number.', 'error')
            return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)
        if payment_type == 'paybill' and (not mpesa_paybill_business_no or not mpesa_paybill_account_no):
            flash('Please provide both Paybill Business Number and Account Number Prefix.', 'error')
            return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)

        # Location Parameters
        country = request.form.get('country', 'Kenya').strip() or 'Kenya'
        county = request.form.get('county', '').strip()
        subcounty = request.form.get('subcounty', '').strip()
        specific_location = request.form.get('specific_location', '').strip()

        latitude_str = request.form.get('latitude', '').strip()
        longitude_str = request.form.get('longitude', '').strip()
        try:
            latitude = float(latitude_str) if latitude_str else None
            longitude = float(longitude_str) if longitude_str else None
        except ValueError:
            latitude = None
            longitude = None

        # Image Uploads
        image_files = request.files.getlist('image_files')
        uploaded_filenames = []
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        for image_file in image_files:
            if image_file and image_file.filename and allowed_file(image_file.filename):
                ext = image_file.filename.rsplit('.', 1)[1].lower()
                unique_name = f"{uuid.uuid4().hex}.{ext}"
                image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
                uploaded_filenames.append(unique_name)

        if house:
            occupied = max(len(house.active_leases), house.occupied_units)
            if total_units < occupied:
                flash(f'Total units cannot be less than currently occupied units ({occupied}).', 'error')
                return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)

            house.house_name = house_name
            house.price = price
            house.total_units = total_units
            house.available_units = total_units - occupied
            house.caretaker_id = caretaker_id
            house.unit_type = unit_type
            house.payment_type = payment_type
            house.mpesa_till_number = mpesa_till_number if payment_type == 'till' else None
            house.mpesa_paybill_business_no = mpesa_paybill_business_no if payment_type == 'paybill' else None
            house.mpesa_paybill_account_no = mpesa_paybill_account_no if payment_type == 'paybill' else None

            house.country = country
            house.county = county
            house.subcounty = subcounty
            house.specific_location = specific_location
            house.latitude = latitude
            house.longitude = longitude
            _sync_house_occupancy(house)

            existing_photos = [p for p in house.image_list if p != 'default_house.jpg']
            if uploaded_filenames:
                existing_photos.extend(uploaded_filenames)
                existing_photos = existing_photos[:5]
                house.image_filenames = json.dumps(existing_photos)
                house.image_filename = existing_photos[0]
            elif not existing_photos:
                house.image_filenames = json.dumps(['default_house.jpg'])
                house.image_filename = 'default_house.jpg'

            db.session.commit()
            flash(f"Property '{house_name}' updated successfully!", 'success')
            return redirect(url_for('landlord_dashboard'))

        if not uploaded_filenames:
            flash('Please upload at least one valid property photo (PNG, JPG, GIF, or WEBP; maximum 5).', 'error')
            return render_template('landlord/manage-houses.html', caretakers=caretakers, house=None)

        initial_photo = uploaded_filenames[0]
        image_list_json = json.dumps(uploaded_filenames[:5])

        new_house = House(
            landlord_id=session['user_id'],
            caretaker_id=caretaker_id,
            house_name=house_name,
            price=price,
            image_filename=initial_photo,
            image_filenames=image_list_json,
            unit_type=unit_type,
            total_units=total_units,
            available_units=total_units,
            status='vacant',
            payment_type=payment_type,
            mpesa_till_number=mpesa_till_number if payment_type == 'till' else None,
            mpesa_paybill_business_no=mpesa_paybill_business_no if payment_type == 'paybill' else None,
            mpesa_paybill_account_no=mpesa_paybill_account_no if payment_type == 'paybill' else None,
            country=country,
            county=county,
            subcounty=subcounty,
            specific_location=specific_location,
            latitude=latitude,
            longitude=longitude
        )

        db.session.add(new_house)
        db.session.commit()

        flash(f"Property '{house_name}' listed successfully!", 'success')
        return redirect(url_for('landlord_dashboard'))

    return render_template('landlord/manage-houses.html', caretakers=caretakers, house=house)


@app.route('/landlord/delete-house/<int:house_id>', methods=['POST'])
@login_required('landlord')
def landlord_delete_house(house_id):
    house = db.get_or_404(House, house_id)
    if house.landlord_id != session['user_id']:
        flash('Unauthorized access to delete this property.', 'error')
        return redirect(url_for('landlord_dashboard'))

    if house.occupied_units > 0:
        flash('Cannot delete a property with occupied units. Vacate all units first.', 'error')
        return redirect(url_for('landlord_dashboard'))

    house_name = house.house_name
    db.session.delete(house)
    db.session.commit()
    flash(f"Property '{house_name}' has been removed.", 'success')
    return redirect(url_for('landlord_dashboard'))


@app.route('/landlord/caretakers', methods=['GET', 'POST'])
@login_required('landlord')
def landlord_caretakers():
    if request.method == 'POST':
        username = request.form.get('caretaker_username', '').strip()
        email = request.form.get('caretaker_email', '').strip().lower()
        phone_number = request.form.get('caretaker_phone', '').strip()
        password = request.form.get('caretaker_password', '').strip()

        if not username or not email or not phone_number or not password:
            flash('Please fill in all caretaker details.', 'error')
            return redirect(url_for('landlord_caretakers'))
        if len(password) < 6:
            flash('Temporary password must be at least 6 characters long.', 'error')
            return redirect(url_for('landlord_caretakers'))
        if User.query.filter_by(username=username).first():
            flash('Caretaker username already exists.', 'error')
            return redirect(url_for('landlord_caretakers'))
        if User.query.filter_by(email=email).first():
            flash('Caretaker email already exists.', 'error')
            return redirect(url_for('landlord_caretakers'))

        new_caretaker = User(username=username, email=email, phone_number=phone_number, role='caretaker')
        new_caretaker.set_password(password)
        db.session.add(new_caretaker)
        db.session.commit()
        flash(f'Caretaker account created for {username}!', 'success')
        return redirect(url_for('landlord_caretakers'))

    # Gather info on all caretakers and how they are performing on landlord's houses
    caretakers = User.query.filter_by(role='caretaker').all()
    caretakers_stats = []
    
    for caretaker in caretakers:
        # Get properties assigned to this caretaker owned by current landlord
        properties = House.query.filter_by(
            caretaker_id=caretaker.id,
            landlord_id=session['user_id']
        ).all()
        
        if not properties:
            continue
            
        properties_count = sum(max(1, h.total_units or 1) for h in properties)
        occupied_count = sum(h.occupied_units for h in properties)
        vacant_count = sum(h.available_units or 0 for h in properties)
        
        # Get issues for these houses
        house_ids = [h.id for h in properties]
        issues = MaintenanceIssue.query.filter(MaintenanceIssue.house_id.in_(house_ids)).all()
        total_issues = len(issues)
        resolved_issues = len([i for i in issues if i.tracking_status == 'resolved'])
        
        caretakers_stats.append({
            'caretaker': caretaker,
            'properties': properties,
            'properties_count': properties_count,
            'occupied_count': occupied_count,
            'vacant_count': vacant_count,
            'total_issues': total_issues,
            'resolved_issues': resolved_issues
        })
        
    return render_template('landlord/caretaker-view.html', caretakers_stats=caretakers_stats)


@app.route('/landlord/issues')
@login_required('landlord')
def landlord_issues():
    owned_houses = House.query.filter_by(landlord_id=session['user_id']).all()
    house_ids = [h.id for h in owned_houses]
    issues = MaintenanceIssue.query.filter(MaintenanceIssue.house_id.in_(house_ids)).order_by(MaintenanceIssue.timestamp.desc()).all() if house_ids else []
    return render_template('landlord/issues.html', issues=issues)


@app.route('/landlord/contact-admin', methods=['GET', 'POST'])
@login_required('landlord')
def landlord_contact_admin():
    if request.method == 'POST':
        subject = request.form.get('ticket_subject', '').strip()
        body = request.form.get('ticket_body', '').strip()

        if not subject or not body:
            flash('Both subject and description are required.', 'error')
            return redirect(url_for('landlord_contact_admin'))

        ticket = SupportTicket(
            landlord_id=session['user_id'],
            ticket_subject=subject,
            ticket_body=body,
            resolution_status='open'
        )
        db.session.add(ticket)
        db.session.commit()

        flash('Support ticket logged successfully! System administrator will address it.', 'success')
        return redirect(url_for('landlord_contact_admin'))

    tickets = SupportTicket.query.filter_by(landlord_id=session['user_id']).order_by(SupportTicket.created_at.desc()).all()
    return render_template('landlord/contact-admin.html', tickets=tickets)


# --- Caretaker Portal ---

@app.route('/caretaker/dashboard')
@login_required('caretaker')
def caretaker_dashboard():
    houses = House.query.filter_by(caretaker_id=session['user_id']).all()

    house_ids = [h.id for h in houses]
    payments = Payment.query.filter(Payment.house_id.in_(house_ids)).order_by(Payment.payment_date.desc()).all() if house_ids else []
    overdue_houses = get_overdue_houses(houses)
    total_units_count = sum(max(1, h.total_units or 1) for h in houses)
    occupied_units_count = sum(h.occupied_units for h in houses)
    vacant_units_count = sum(h.available_units or 0 for h in houses)

    return render_template(
        'caretaker/dashboard.html',
        houses=houses,
        payments=payments,
        overdue_houses=overdue_houses,
        total_units_count=total_units_count,
        occupied_units_count=occupied_units_count,
        vacant_units_count=vacant_units_count
    )


@app.route('/caretaker/toggle-occupancy/<int:house_id>', methods=['POST'])
@login_required(['caretaker', 'landlord'])
def caretaker_toggle_occupancy(house_id):
    house = db.get_or_404(House, house_id)

    if house.caretaker_id != session['user_id'] and house.landlord_id != session['user_id']:
        return jsonify({'success': False, 'message': 'Unauthorized to modify this property.'}), 403

    data = request.get_json(silent=True) or {}
    action = data.get('action')

    if (house.total_units or 1) == 1 and not action:
        action = 'vacate' if house.status == 'occupied' else 'occupy'

    if action == 'vacate':
        if (house.total_units or 1) == 1 and house.status == 'occupied':
            house.available_units = 0
        if house.available_units >= house.total_units:
            return jsonify({'success': False, 'message': 'All units are already vacant.'}), 400
        house.available_units = min(house.total_units, (house.available_units or 0) + 1)
        latest_lease = Lease.query.filter_by(house_id=house.id, status='active').order_by(Lease.started_at.desc()).first()
        if latest_lease:
            latest_lease.status = 'vacated'
        if house.total_units == 1:
            house.tenant_id = None
        _sync_house_occupancy(house)
        msg = (
            f"House '{house.house_name}' marked as VACANT."
            if house.total_units == 1
            else f"1 unit vacated in '{house.house_name}' ({house.available_units}/{house.total_units} available)."
        )
    else:
        if (house.total_units or 1) == 1 and house.status == 'vacant':
            house.available_units = 1
        if (house.available_units or 0) <= 0:
            return jsonify({'success': False, 'message': 'All units are already occupied.'}), 400
        house.available_units = max(0, (house.available_units or 0) - 1)
        _sync_house_occupancy(house)
        msg = (
            f"House '{house.house_name}' marked as OCCUPIED."
            if house.total_units == 1
            else f"1 unit marked occupied in '{house.house_name}' ({house.available_units}/{house.total_units} available)."
        )

    db.session.commit()
    return jsonify({
        'success': True,
        'new_status': house.status,
        'total_units': house.total_units,
        'available_units': house.available_units,
        'occupied_units': house.occupied_units,
        'message': msg
    })


@app.route('/caretaker/vacate-lease/<int:lease_id>', methods=['POST'])
@login_required(['caretaker', 'landlord'])
def caretaker_vacate_lease(lease_id):
    lease = db.get_or_404(Lease, lease_id)
    house = lease.house

    if house.caretaker_id != session['user_id'] and house.landlord_id != session['user_id']:
        flash('Unauthorized to modify this tenancy.', 'error')
        return redirect(url_for('index'))

    if lease.status == 'active':
        lease.status = 'vacated'
        house.available_units = min(house.total_units, (house.available_units or 0) + 1)
        if house.tenant_id == lease.tenant_id:
            house.tenant_id = None
        _sync_house_occupancy(house)
        db.session.commit()
        flash(f"{lease.tenant.username} checked out of {house.house_name} ({lease.unit_label}).", 'success')

    return redirect(request.referrer or get_dashboard_url())


@app.route('/caretaker/issues')
@login_required('caretaker')
def caretaker_issues():
    supervised_houses = House.query.filter_by(caretaker_id=session['user_id']).all()
    house_ids = [h.id for h in supervised_houses]
    issues = MaintenanceIssue.query.filter(MaintenanceIssue.house_id.in_(house_ids)).order_by(MaintenanceIssue.timestamp.desc()).all() if house_ids else []

    return render_template('caretaker/issues.html', issues=issues)


@app.route('/caretaker/update-issue/<int:issue_id>', methods=['POST'])
@login_required(['caretaker', 'landlord'])
def caretaker_update_issue(issue_id):
    issue = db.get_or_404(MaintenanceIssue, issue_id)
    house = db.session.get(House, issue.house_id)

    if not house or (house.caretaker_id != session['user_id'] and house.landlord_id != session['user_id']):
        return jsonify({'success': False, 'message': 'Unauthorized to modify this issue.'}), 403

    data = request.get_json(silent=True)
    if not data or 'status' not in data:
        return jsonify({'success': False, 'message': 'Status parameter is required.'}), 400

    new_status = data['status']
    if new_status not in ['pending', 'in progress', 'resolved']:
        return jsonify({'success': False, 'message': 'Invalid status configuration.'}), 400

    issue.tracking_status = new_status
    db.session.commit()

    return jsonify({'success': True, 'message': f"Ticket #{issue.id} status set to '{new_status}'."})


# --- Admin Portal ---

@app.route('/admin/dashboard')
@login_required('admin')
def admin_dashboard():
    total_users = User.query.count()
    all_houses = House.query.all()
    active_tenancies = sum(h.occupied_units for h in all_houses)
    gross_revenue = sum(h.price * h.occupied_units for h in all_houses)
    
    pending_tickets = SupportTicket.query.filter_by(resolution_status='open').count()
    
    # Group users by role
    users_by_role = {}
    for r in ['admin', 'landlord', 'caretaker', 'tenant']:
        users_by_role[r] = User.query.filter_by(role=r).count()
        
    return render_template(
        'admin/dashboard.html',
        total_users=total_users,
        active_tenancies=active_tenancies,
        gross_revenue=gross_revenue,
        pending_tickets=pending_tickets,
        users_by_role=users_by_role
    )


@app.route('/admin/manage-users')
@login_required('admin')
def admin_manage_users():
    users = User.query.all()
    return render_template('admin/manage-users.html', users=users)


@app.route('/admin/delete-user/<int:user_id>', methods=['POST'])
@login_required('admin')
def admin_delete_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.role == 'admin':
        flash('Administrator accounts cannot be deleted.', 'error')
        return redirect(url_for('admin_manage_users'))
        
    # Cascading deletions
    # Unassign caretaker role from any remaining houses
    for p in House.query.filter_by(caretaker_id=user.id).all():
        p.caretaker_id = None

    if user.role == 'landlord':
        # Unlink landlord properties
        properties = House.query.filter_by(landlord_id=user.id).all()
        for p in properties:
            db.session.delete(p)

        # Delete landlord support tickets
        tickets = SupportTicket.query.filter_by(landlord_id=user.id).all()
        for t in tickets:
            db.session.delete(t)

    elif user.role == 'tenant':
        # Vacate active leases held by this tenant
        active_leases = Lease.query.filter_by(tenant_id=user.id, status='active').all()
        for lease in active_leases:
            lease.status = 'vacated'
            h = lease.house
            h.available_units = min(h.total_units, (h.available_units or 0) + 1)
            if h.tenant_id == user.id:
                h.tenant_id = None
            _sync_house_occupancy(h)

        # Vacate any legacy properties rented by this tenant
        properties = House.query.filter_by(tenant_id=user.id).all()
        for p in properties:
            p.tenant_id = None
            p.available_units = min(p.total_units, (p.available_units or 0) + 1)
            _sync_house_occupancy(p)

        # Delete reported maintenance issues
        issues = MaintenanceIssue.query.filter_by(tenant_id=user.id).all()
        for i in issues:
            db.session.delete(i)

        # Delete payments associated with this tenant
        payments = Payment.query.filter_by(tenant_id=user.id).all()
        for pay in payments:
            db.session.delete(pay)
            
    db.session.delete(user)
    db.session.commit()
    
    flash(f"Account for user '{user.username}' has been deleted.", 'success')
    return redirect(url_for('admin_manage_users'))


@app.route('/admin/view-properties')
@login_required('admin')
def admin_view_properties():
    houses = House.query.all()
    return render_template('admin/view-properties.html', houses=houses)


@app.route('/admin/support-tickets')
@login_required('admin')
def admin_support_tickets():
    tickets = SupportTicket.query.order_by(SupportTicket.created_at.desc()).all()
    return render_template('admin/support-tickets.html', tickets=tickets)


@app.route('/admin/resolve-ticket/<int:ticket_id>', methods=['POST'])
@login_required('admin')
def admin_resolve_ticket(ticket_id):
    ticket = db.get_or_404(SupportTicket, ticket_id)
    ticket.resolution_status = 'resolved'
    db.session.commit()
    return jsonify({'success': True, 'message': f"Support claim #{ticket.id} marked as RESOLVED."})


# --- Run Server ---
if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', 'True').lower() == 'true'
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', 5000))
    app.run(host=host, port=port, debug=debug_mode)
