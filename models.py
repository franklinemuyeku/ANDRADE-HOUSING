import json
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash


def utc_now():
    """Return a naive UTC datetime compatible with existing SQLite columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone_number = db.Column(db.String(20), nullable=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin', 'landlord', 'caretaker', 'tenant'

    # Relationships
    houses_owned = db.relationship('House', foreign_keys='House.landlord_id', backref='landlord', lazy=True)
    houses_supervised = db.relationship('House', foreign_keys='House.caretaker_id', backref='caretaker', lazy=True)
    houses_rented = db.relationship('House', foreign_keys='House.tenant_id', backref='tenant', lazy=True)
    maintenance_issues = db.relationship('MaintenanceIssue', backref='tenant', lazy=True)
    support_tickets = db.relationship('SupportTicket', backref='landlord', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'


class House(db.Model):
    __tablename__ = 'houses'

    id = db.Column(db.Integer, primary_key=True)
    landlord_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    caretaker_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    house_name = db.Column(db.String(128), nullable=False)
    price = db.Column(db.Float, nullable=False)
    image_filename = db.Column(db.String(256), nullable=False, default='default_house.jpg')
    image_filenames = db.Column(db.Text, nullable=False, default='["default_house.jpg"]')
    unit_type = db.Column(db.String(32), nullable=False, default='other')
    total_units = db.Column(db.Integer, nullable=False, default=1)
    available_units = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(20), nullable=False, default='vacant')  # 'vacant', 'occupied'
    
    payment_type = db.Column(db.String(10), nullable=False, default='till')  # 'till', 'paybill'
    mpesa_till_number = db.Column(db.String(32), nullable=True)
    mpesa_paybill_business_no = db.Column(db.String(32), nullable=True)
    mpesa_paybill_account_no = db.Column(db.String(32), nullable=True)

    # Location Parameters
    country = db.Column(db.String(64), nullable=False, default='Kenya')
    county = db.Column(db.String(64), nullable=True)
    subcounty = db.Column(db.String(64), nullable=True)
    specific_location = db.Column(db.String(256), nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)

    # Relationships
    issues = db.relationship('MaintenanceIssue', backref='house', lazy=True, cascade="all, delete-orphan")
    leases = db.relationship('Lease', backref='house', lazy=True, cascade="all, delete-orphan")

    @property
    def occupied_units(self):
        total = max(1, self.total_units or 1)
        avail = max(0, min(total, self.available_units if self.available_units is not None else (0 if self.status == 'occupied' else total)))
        return total - avail

    @property
    def active_leases(self):
        return [lease for lease in self.leases if lease.status == 'active']

    @property
    def image_list(self):
        try:
            if self.image_filenames:
                values = json.loads(self.image_filenames)
                if isinstance(values, list) and values:
                    return values
        except Exception:
            pass
        return [self.image_filename or 'default_house.jpg']

    def __repr__(self):
        return f'<House {self.house_name} - {self.status}>'


class MaintenanceIssue(db.Model):
    __tablename__ = 'maintenance_issues'

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    house_id = db.Column(db.Integer, db.ForeignKey('houses.id'), nullable=False)
    text_content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=utc_now)
    tracking_status = db.Column(db.String(20), nullable=False, default='pending')  # 'pending', 'in progress', 'resolved'

    def __repr__(self):
        return f'<MaintenanceIssue {self.id} for House {self.house_id} - {self.tracking_status}>'


class SupportTicket(db.Model):
    __tablename__ = 'support_tickets'

    id = db.Column(db.Integer, primary_key=True)
    landlord_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    ticket_subject = db.Column(db.String(256), nullable=False)
    ticket_body = db.Column(db.Text, nullable=False)
    resolution_status = db.Column(db.String(20), nullable=False, default='open')  # 'open', 'resolved'
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    def __repr__(self):
        return f'<SupportTicket {self.id} - {self.resolution_status}>'


class Lease(db.Model):
    __tablename__ = 'leases'

    id = db.Column(db.Integer, primary_key=True)
    house_id = db.Column(db.Integer, db.ForeignKey('houses.id'), nullable=False)
    tenant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    unit_label = db.Column(db.String(64), nullable=False, default='Unit 1')
    status = db.Column(db.String(20), nullable=False, default='active')  # 'active', 'vacated'
    started_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    tenant = db.relationship('User', backref=db.backref('leases', lazy=True, cascade="all, delete-orphan"))

    def __repr__(self):
        return f'<Lease {self.id} House {self.house_id} Tenant {self.tenant_id} ({self.status})>'


class Payment(db.Model):
    __tablename__ = 'payments'

    id = db.Column(db.Integer, primary_key=True)
    house_id = db.Column(db.Integer, db.ForeignKey('houses.id'), nullable=False)
    tenant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_date = db.Column(db.DateTime, nullable=False, default=utc_now)
    status = db.Column(db.String(20), nullable=False, default='completed')  # 'completed', 'pending', 'failed'
    phone_number = db.Column(db.String(20), nullable=True)
    transaction_code = db.Column(db.String(32), nullable=True, unique=True)
    payment_type = db.Column(db.String(10), nullable=False, default='till')  # 'till', 'paybill'

    # Relationships
    house = db.relationship('House', backref=db.backref('payments', lazy=True, cascade="all, delete-orphan"))
    tenant = db.relationship('User', backref=db.backref('payments', lazy=True, cascade="all, delete-orphan"))

    def __repr__(self):
        return f'<Payment {self.id} - KES {self.amount} ({self.status})>'

