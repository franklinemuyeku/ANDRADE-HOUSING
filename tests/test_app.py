import io
import os
import tempfile
import unittest

# Configure an isolated temporary database before importing app
_temp_dir = tempfile.TemporaryDirectory()
os.environ['DATABASE_URL'] = f"sqlite:///{os.path.join(_temp_dir.name, 'test.db')}"
os.environ['SECRET_KEY'] = 'test-secret-key'

import app as housing_app
from models import db, User, House, Lease, MaintenanceIssue, SupportTicket, Payment


class AndradeHousingTestCase(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        with housing_app.app.app_context():
            db.session.remove()
            db.engine.dispose()
        _temp_dir.cleanup()

    def setUp(self):
        housing_app.app.config['TESTING'] = True
        housing_app.app.config['UPLOAD_FOLDER'] = os.path.join(_temp_dir.name, 'uploads')
        os.makedirs(housing_app.app.config['UPLOAD_FOLDER'], exist_ok=True)
        self.client = housing_app.app.test_client()

        with housing_app.app.app_context():
            db.drop_all()
            db.create_all()

            self.admin = User(username='admin', email='admin@andrade.com', role='admin')
            self.admin.set_password('admin123')
            self.landlord = User(username='landlord1', email='landlord1@test.com', phone_number='0700000001', role='landlord')
            self.landlord.set_password('pass1234')
            self.caretaker = User(username='caretaker1', email='caretaker1@test.com', phone_number='0700000002', role='caretaker')
            self.caretaker.set_password('pass1234')
            self.tenant = User(username='tenant1', email='tenant1@test.com', phone_number='0700000003', role='tenant')
            self.tenant.set_password('pass1234')

            db.session.add_all([self.admin, self.landlord, self.caretaker, self.tenant])
            db.session.commit()

            self.house_till = House(
                landlord_id=self.landlord.id,
                caretaker_id=self.caretaker.id,
                house_name='Test Till Suite',
                price=25000.0,
                unit_type='studio',
                status='vacant',
                payment_type='till',
                mpesa_till_number='8899120',
                country='Kenya',
                county='Nairobi',
                subcounty='Westlands',
                specific_location='Muthithi Road',
                latitude=-1.2678,
                longitude=36.8118,
            )
            self.house_paybill = House(
                landlord_id=self.landlord.id,
                caretaker_id=self.caretaker.id,
                house_name='Test Paybill Villa',
                price=30000.0,
                unit_type='bedsitter',
                status='vacant',
                payment_type='paybill',
                mpesa_paybill_business_no='247247',
                mpesa_paybill_account_no='ANDRADE-',
                country='Kenya',
                county='Kiambu',
                subcounty='Ruiru',
                specific_location='Tatu City',
            )
            db.session.add_all([self.house_till, self.house_paybill])
            db.session.commit()

            self.till_id = self.house_till.id
            self.paybill_id = self.house_paybill.id
            self.landlord_id = self.landlord.id
            self.caretaker_id = self.caretaker.id
            self.tenant_id = self.tenant.id

    def login(self, username_or_email, password):
        return self.client.post(
            '/auth/login',
            data={'username_or_email': username_or_email, 'password': password},
            follow_redirects=True,
        )

    def logout(self):
        return self.client.get('/auth/logout', follow_redirects=True)

    def test_public_pages_and_locations_api(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Test Till Suite', res.data)

        res = self.client.get('/tenant/explore?county=Nairobi')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Test Till Suite', res.data)
        self.assertNotIn(b'Test Paybill Villa', res.data)

        res = self.client.get('/api/locations')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn('Kenya', data)
        self.assertIn('Nairobi', data['Kenya'])

        res = self.client.get(f'/tenant/house-detail/{self.till_id}')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Test Till Suite', res.data)

    def test_registration_role_guard_and_login(self):
        # Attempt privilege escalation via role='admin'
        res = self.client.post(
            '/auth/register',
            data={
                'username': 'hacker',
                'email': 'hacker@test.com',
                'phone_number': '0711111111',
                'role': 'admin',
                'password': 'password123',
            },
            follow_redirects=True,
        )
        self.assertIn(b'Invalid account type selected', res.data)
        with housing_app.app.app_context():
            self.assertIsNone(User.query.filter_by(username='hacker').first())

        # Valid tenant registration
        res = self.client.post(
            '/auth/register',
            data={
                'username': 'newtenant',
                'email': 'NewTenant@test.com',
                'phone_number': '0711111112',
                'role': 'tenant',
                'password': 'password123',
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Account registered successfully', res.data)

    def test_tenant_till_and_paybill_payment_and_issue_flow(self):
        self.login('tenant1', 'pass1234')

        # Render Paybill page and verify prefix renders properly
        res = self.client.get(f'/tenant/pay-rent/{self.paybill_id}')
        self.assertEqual(res.status_code, 200)
        self.assertIn(f'ANDRADE-{self.tenant_id}-{self.paybill_id}'.encode(), res.data)

        # Complete STK Push JSON payment for Till house
        res = self.client.post(
            f'/tenant/pay-rent/{self.till_id}',
            json={'mpesa_code': 'ABC1234567', 'phone_number': '0700000003'},
        )
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertTrue(payload['success'])
        payment_id = payload['payment_id']

        # Duplicate code should fail
        res_dup = self.client.post(
            f'/tenant/pay-rent/{self.till_id}',
            json={'mpesa_code': 'ABC1234567', 'phone_number': '0700000003'},
        )
        self.assertEqual(res_dup.status_code, 400)
        self.assertFalse(res_dup.get_json()['success'])

        # Receipt renders
        res_rec = self.client.get(f'/tenant/receipt/{payment_id}')
        self.assertEqual(res_rec.status_code, 200)
        self.assertIn(b'ABC1234567', res_rec.data)

        # Report maintenance issue
        res_issue = self.client.post(
            '/tenant/report-issue',
            data={'text_content': 'Kitchen sink is leaking'},
            follow_redirects=True,
        )
        self.assertEqual(res_issue.status_code, 200)
        self.assertIn(b'Kitchen sink is leaking', res_issue.data)

    def test_caretaker_and_landlord_toggle_and_issue_update(self):
        # First create an issue on house_till
        with housing_app.app.app_context():
            house = db.session.get(House, self.till_id)
            house.status = 'occupied'
            house.tenant_id = self.tenant_id
            issue = MaintenanceIssue(
                tenant_id=self.tenant_id,
                house_id=self.till_id,
                text_content='Broken lock',
                tracking_status='pending',
            )
            db.session.add(issue)
            db.session.commit()
            issue_id = issue.id

        # Unauthorized user (tenant) gets 403 JSON
        self.login('tenant1', 'pass1234')
        res = self.client.post(f'/caretaker/toggle-occupancy/{self.till_id}', json={})
        self.assertEqual(res.status_code, 403)
        self.logout()

        # Caretaker can update issue and toggle occupancy
        self.login('caretaker1', 'pass1234')
        res = self.client.post(
            f'/caretaker/update-issue/{issue_id}',
            json={'status': 'resolved'},
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json()['success'])

        res = self.client.post(f'/caretaker/toggle-occupancy/{self.till_id}', json={})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()['new_status'], 'vacant')
        self.logout()

        # Landlord can also toggle occupancy
        self.login('landlord1', 'pass1234')
        res = self.client.post(f'/caretaker/toggle-occupancy/{self.till_id}', json={})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()['new_status'], 'occupied')

    def test_landlord_manage_and_delete_house_and_admin_flow(self):
        self.login('landlord1', 'pass1234')

        # Create a new house with an image upload (including non-ASCII filename)
        fake_img = (io.BytesIO(b'fake-png-bytes'), '房子.png')
        res = self.client.post(
            '/landlord/manage-houses',
            data={
                'house_name': 'Skyline Loft',
                'price': '42000',
                'caretaker_id': str(self.caretaker_id),
                'unit_type': 'other',
                'unit_type_other': 'Loft',
                'payment_type': 'till',
                'mpesa_till_number': '1234567',
                'country': 'Kenya',
                'county': 'Nairobi',
                'subcounty': 'Kilimani',
                'specific_location': 'Argwings Kodhek',
                'image_files': fake_img,
            },
            content_type='multipart/form-data',
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Skyline Loft', res.data)

        with housing_app.app.app_context():
            loft = House.query.filter_by(house_name='Skyline Loft').first()
            self.assertIsNotNone(loft)
            loft_id = loft.id

        # Delete the vacant house
        res = self.client.post(f'/landlord/delete-house/{loft_id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'has been removed', res.data)

        # Submit support ticket to admin
        res = self.client.post(
            '/landlord/contact-admin',
            data={'ticket_subject': 'Billing Query', 'ticket_body': 'Need statement'},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Billing Query', res.data)
        self.logout()

        # Admin resolves ticket and deletes tenant user
        self.login('admin', 'admin123')
        with housing_app.app.app_context():
            ticket = SupportTicket.query.filter_by(ticket_subject='Billing Query').first()
            ticket_id = ticket.id

        res = self.client.post(f'/admin/resolve-ticket/{ticket_id}', json={})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json()['success'])

        res = self.client.post(f'/admin/delete-user/{self.tenant_id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'has been deleted', res.data)

    def test_multi_unit_bedsitters_allocation_and_vacate(self):
        with housing_app.app.app_context():
            tenant2 = User(username='tenant2', email='tenant2@test.com', phone_number='0700000004', role='tenant')
            tenant2.set_password('pass1234')
            db.session.add(tenant2)
            db.session.commit()
            tenant2_id = tenant2.id

        # Landlord lists 10 bedsitters under one listing
        self.login('landlord1', 'pass1234')
        fake_img = (io.BytesIO(b'fake-img-bytes'), 'bedsitter.jpg')
        res = self.client.post(
            '/landlord/manage-houses',
            data={
                'house_name': 'Greenview Bedsitters',
                'price': '8500',
                'total_units': '10',
                'caretaker_id': str(self.caretaker_id),
                'unit_type': 'bedsitter',
                'payment_type': 'till',
                'mpesa_till_number': '5556667',
                'country': 'Kenya',
                'county': 'Nairobi',
                'subcounty': 'Kasarani',
                'specific_location': 'Seasons Road',
                'image_files': fake_img,
            },
            content_type='multipart/form-data',
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'10/10 avail', res.data)
        self.logout()

        with housing_app.app.app_context():
            block = House.query.filter_by(house_name='Greenview Bedsitters').first()
            self.assertIsNotNone(block)
            self.assertEqual(block.total_units, 10)
            self.assertEqual(block.available_units, 10)
            block_id = block.id

        # Tenant 1 books 1 bedsitter -> 9 remain available and property stays listed
        self.login('tenant1', 'pass1234')
        res = self.client.post(
            f'/tenant/pay-rent/{block_id}',
            json={'mpesa_code': 'BEDUNIT001', 'phone_number': '0700000003'},
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json()['success'])

        res_home = self.client.get('/')
        self.assertIn(b'Greenview Bedsitters', res_home.data)
        self.assertIn(b'9 of 10 Left', res_home.data)
        self.logout()

        # Tenant 2 books another bedsitter -> 8 remain available
        self.login('tenant2', 'pass1234')
        res = self.client.post(
            f'/tenant/pay-rent/{block_id}',
            json={'mpesa_code': 'BEDUNIT002', 'phone_number': '0700000004'},
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json()['success'])

        res_my = self.client.get('/tenant/my-house')
        self.assertEqual(res_my.status_code, 200)
        self.assertIn(b'Greenview Bedsitters', res_my.data)
        self.assertIn(b'Unit 2', res_my.data)
        self.logout()

        with housing_app.app.app_context():
            block = db.session.get(House, block_id)
            self.assertEqual(block.available_units, 8)
            self.assertEqual(block.status, 'vacant')
            lease_t2 = Lease.query.filter_by(house_id=block_id, tenant_id=tenant2_id, status='active').first()
            self.assertIsNotNone(lease_t2)
            lease_t2_id = lease_t2.id

        # Landlord vacates Tenant 2's lease -> 9 units available again
        self.login('landlord1', 'pass1234')
        res = self.client.post(f'/caretaker/vacate-lease/{lease_t2_id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'9/10 avail', res.data)


if __name__ == '__main__':
    unittest.main()
