import unittest
from app import app

class TestRoutes(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_homepage(self):
        response = self.app.get('/')
        self.assertEqual(response.status_code, 200)
        # Check if the brand / navbar / statistics elements are in the response
        self.assertIn(b'Campus Portals', response.data)
        self.assertIn(b'Placement Rate', response.data)

    def test_login_page(self):
        response = self.app.get('/login')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Welcome Back', response.data)
        self.assertIn(b'Access Level', response.data)

    def test_admin_dashboard_redirect(self):
        response = self.app.get('/admin')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.headers.get('Location', ''))

    def test_teacher_dashboard_redirect(self):
        response = self.app.get('/teacher')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.headers.get('Location', ''))

    def test_student_dashboard_redirect(self):
        response = self.app.get('/student')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.headers.get('Location', ''))

    def test_csrf_protection(self):
        # Post request to a route without CSRF token should fail with 403 or 400
        response = self.app.post('/login', data={
            'user_id': 'student1',
            'password': 'bad_password',
            'role': 'student'
        })
        self.assertIn(response.status_code, [400, 403])

    def test_login_lockout(self):
        import sqlite3
        import re

        conn = sqlite3.connect("students.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT reg FROM students LIMIT 1")
        student = cur.fetchone()
        conn.close()

        if student:
            reg = student['reg']
            
            # Reset student status just in case it was locked from prior runs
            conn = sqlite3.connect("students.db")
            cur = conn.cursor()
            cur.execute("UPDATE students SET login_attempts=0, is_locked=0 WHERE reg=?", (reg,))
            conn.commit()
            conn.close()

            # Retrieve login form to extract valid CSRF token
            get_resp = self.app.get('/login')
            html = get_resp.data.decode('utf-8')
            match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
            self.assertTrue(match, "CSRF token not found in login page HTML")
            csrf_token = match.group(1)

            # Attempt failed logins 5 times
            for _ in range(5):
                response = self.app.post('/login', data={
                    'user_id': reg,
                    'password': 'incorrect_password_123',
                    'role': 'student',
                    '_csrf_token': csrf_token
                }, follow_redirects=True)
            
            # Verify user account lock status on disk
            conn = sqlite3.connect("students.db")
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT is_locked FROM students WHERE reg=?", (reg,))
            user = cur.fetchone()
            conn.close()
            
            self.assertEqual(user['is_locked'], 1, "User should be locked out after 5 failed attempts")

            # Try login again, should show lockout error message
            response = self.app.post('/login', data={
                'user_id': reg,
                'password': 'incorrect_password_123',
                'role': 'student',
                '_csrf_token': csrf_token
            }, follow_redirects=True)
            self.assertIn(b'locked', response.data.lower())

            # Cleanup / Unlock student account
            conn = sqlite3.connect("students.db")
            cur = conn.cursor()
            cur.execute("UPDATE students SET login_attempts=0, is_locked=0 WHERE reg=?", (reg,))
            conn.commit()
            conn.close()

    def test_invalid_file_upload(self):
        import re
        import io

        # Fetch login page and extract CSRF token
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        self.assertTrue(match)
        csrf_token = match.group(1)

        # Log in as admin
        login_resp = self.app.post('/login', data={
            'user_id': 'admin',
            'password': 'admin123',
            'role': 'admin',
            '_csrf_token': csrf_token
        }, follow_redirects=True)
        self.assertIn(b'system administration', login_resp.data.lower())

        # Retrieve profile page to get active CSRF token for the profile form
        profile_get = self.app.get('/profile')
        profile_html = profile_get.data.decode('utf-8')
        match_profile = re.search(r'name="_csrf_token"\s+value="([^"]+)"', profile_html)
        self.assertTrue(match_profile)
        profile_csrf_token = match_profile.group(1)

        # Attempt to upload malicious/illegal file format (.py script instead of image)
        data = {
            '_csrf_token': profile_csrf_token,
            'name': 'Admin User',
            'email': 'admin@example.com',
            'phone': '1234567890',
            'address': 'Test Address',
            'profile_photo': (io.BytesIO(b"print('malicious code')"), 'hack.py')
        }

        response = self.app.post('/profile', data=data, content_type='multipart/form-data', follow_redirects=True)
        # Verify validation error is flashed to the user
        self.assertIn(b'Invalid photo format', response.data)

    def test_student_registration_without_marks(self):
        import sqlite3
        import re

        # Fetch login page and extract CSRF token
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        self.assertTrue(match)
        csrf_token = match.group(1)

        # Log in as admin
        login_resp = self.app.post('/login', data={
            'user_id': 'admin',
            'password': 'admin123',
            'role': 'admin',
            '_csrf_token': csrf_token
        }, follow_redirects=True)
        self.assertIn(b'system administration', login_resp.data.lower())

        # Extract CSRF token from the admin dashboard page
        admin_resp = self.app.get('/admin')
        admin_html = admin_resp.data.decode('utf-8')
        match_admin = re.search(r'name="_csrf_token"\s+value="([^"]+)"', admin_html)
        self.assertTrue(match_admin)
        admin_csrf = match_admin.group(1)

        # Register a student without any subject marks
        test_reg = "TEST_NO_MARKS_123"
        add_resp = self.app.post('/add', data={
            '_csrf_token': admin_csrf,
            'name': 'Test Student No Marks',
            'reg': test_reg,
            'branch': 'CSE',
            'semester': '1',
            'fee': '1000.00'
        }, follow_redirects=True)

        self.assertIn(b'student added successfully', add_resp.data.lower())

        # Query database directly to verify calculations
        conn = sqlite3.connect("students.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT * FROM students WHERE reg = ?", (test_reg,))
        student = cur.fetchone()
        
        # Clean up student record immediately to prevent polluting DB
        cur.execute("DELETE FROM students WHERE reg = ?", (test_reg,))
        conn.commit()
        conn.close()

        self.assertIsNotNone(student)
        self.assertEqual(student['m1'], 0)
        self.assertEqual(student['m2'], 0)
        self.assertEqual(student['m3'], 0)
        self.assertEqual(student['m4'], 0)
        self.assertEqual(student['m5'], 0)
        self.assertEqual(student['practical_marks'], 0)
        self.assertEqual(student['total'], 0)
        self.assertEqual(student['avg'], 0.0)
        self.assertEqual(student['grade'], 'N/A')

    def test_parent_login(self):
        import re
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        self.assertTrue(match, "CSRF token not found in login page HTML")
        csrf_token = match.group(1)

        # Attempt to login as parent of Rajesh Kumar (reg 2401001)
        response = self.app.post('/login', data={
            'user_id': 'parent_2401001',
            'password': 'parent123',
            'role': 'parent',
            '_csrf_token': csrf_token
        }, follow_redirects=True)
        
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Parent Dashboard', response.data)
        self.assertIn(b'Rajesh Kumar', response.data)

    def test_non_standard_parent_login(self):
        import re
        import sqlite3
        from werkzeug.security import generate_password_hash

        # Insert non-standard parent usernames directly into the db for testing
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        pw_hash = generate_password_hash("parent123")
        cur.execute("INSERT OR REPLACE INTO parents (username, password) VALUES ('parent_custom', ?)", (pw_hash,))
        cur.execute("INSERT OR REPLACE INTO parents (username, password) VALUES ('parent_custom_2', ?)", (pw_hash,))
        # Back up original 'parent' password if it exists
        cur.execute("SELECT password FROM parents WHERE username='parent'")
        orig_parent = cur.fetchone()
        cur.execute("INSERT OR REPLACE INTO parents (username, password) VALUES ('parent', ?)", (pw_hash,))
        conn.commit()
        conn.close()

        try:
            # 1. Test login with 'parent_custom'
            client1 = app.test_client()
            get_resp = client1.get('/login')
            html = get_resp.data.decode('utf-8')
            match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
            self.assertTrue(match, "CSRF token not found in login page HTML")
            csrf_token = match.group(1)

            response = client1.post('/login', data={
                'user_id': 'parent_custom',
                'password': 'parent123',
                'role': 'parent',
                '_csrf_token': csrf_token
            }, follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'Parent Dashboard', response.data)
            self.assertIn(b'Vantipalli Kiran Kumar', response.data)

            # 2. Test login with 'parent' (no underscore at all)
            client2 = app.test_client()
            get_resp2 = client2.get('/login')
            html2 = get_resp2.data.decode('utf-8')
            match2 = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html2)
            self.assertTrue(match2, "CSRF token not found in login page HTML")
            csrf_token2 = match2.group(1)

            response2 = client2.post('/login', data={
                'user_id': 'parent',
                'password': 'parent123',
                'role': 'parent',
                '_csrf_token': csrf_token2
            }, follow_redirects=True)
            self.assertEqual(response2.status_code, 200)
            self.assertIn(b'Parent Dashboard', response2.data)
            self.assertIn(b'Vantipalli Kiran Kumar', response2.data)
            
        finally:
            # Clean up the test users
            conn = sqlite3.connect("students.db")
            cur = conn.cursor()
            cur.execute("DELETE FROM parents WHERE username='parent_custom'")
            cur.execute("DELETE FROM parents WHERE username='parent_custom_2'")
            if orig_parent:
                cur.execute("UPDATE parents SET password=? WHERE username='parent'", (orig_parent[0],))
            else:
                cur.execute("DELETE FROM parents WHERE username='parent'")
            conn.commit()
            conn.close()

    def test_attendance_qr_flow(self):
        import re
        import sqlite3
        from datetime import datetime

        # 1. Fetch a timetable slot matching student Rajesh Kumar (2401001)'s branch and semester
        conn = sqlite3.connect("students.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT branch, semester FROM students WHERE reg='2401001'")
        stud_row = cur.fetchone()
        student_branch = stud_row['branch']
        student_semester = stud_row['semester']

        cur.execute("SELECT id FROM timetable WHERE branch=? AND semester=? LIMIT 1", (student_branch, student_semester))
        row = cur.fetchone()
        if not row:
            cur.execute("""
                INSERT INTO timetable (branch, semester, day, time_slot, subject, faculty, faculty_id, room)
                VALUES (?, ?, 'Monday', '09:00 - 10:00', 'Data Structures', 'Dr. Mehta', 'mehta', 'Room 101')
            """, (student_branch, student_semester))
            conn.commit()
            cur.execute("SELECT id FROM timetable WHERE branch=? AND semester=? LIMIT 1", (student_branch, student_semester))
            row = cur.fetchone()
        timetable_id = row['id']
        conn.close()

        # 2. Log in as admin/teacher to generate session QR
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        self.assertTrue(match)
        csrf_token = match.group(1)

        self.app.post('/login', data={
            'user_id': 'admin',
            'password': 'admin123',
            'role': 'admin',
            '_csrf_token': csrf_token
        }, follow_redirects=True)

        # Generate QR Session (compatibility route which creates attendance_sessions record)
        gen_resp = self.app.get(f'/generate_qr_session/{timetable_id}', follow_redirects=True)
        self.assertEqual(gen_resp.status_code, 200)

        # Query database to retrieve the active session details
        conn = sqlite3.connect("students.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT session_id, class_token FROM attendance_sessions WHERE status='active' AND branch=? AND semester=? ORDER BY id DESC LIMIT 1", (student_branch, student_semester))
        sess_row = cur.fetchone()
        conn.close()

        self.assertIsNotNone(sess_row, "An active attendance session should be created in the database")
        session_id = sess_row['session_id']
        token = sess_row['class_token']
        self.assertEqual(len(token), 6)
        self.assertTrue(token.isdigit(), f"Token {token} should be purely numeric digits")

        # 3. Log out and login as student
        self.app.get('/logout')
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        csrf_token = match.group(1)

        # Login as student (Rajesh Kumar, CSE, Sem 3)
        student_login_resp = self.app.post('/login', data={
            'user_id': '2401001',
            'password': 'student123',
            'role': 'student',
            '_csrf_token': csrf_token
        }, follow_redirects=True)
        self.assertIn(b'Student Dashboard', student_login_resp.data)

        # Get scan attendance page to obtain CSRF token
        scan_resp = self.app.get(f'/attendance/scan/{session_id}')
        scan_html = scan_resp.data.decode('utf-8')
        match_scan = re.search(r'name="_csrf_token"\s+value="([^"]+)"', scan_html)
        self.assertTrue(match_scan)
        scan_csrf = match_scan.group(1)

        # Clear any existing attendance for this student/session to prevent conflict
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        cur.execute("DELETE FROM attendance WHERE reg='2401001' AND session_id=?", (session_id,))
        conn.commit()
        conn.close()

        # Submit the 6-digit token to register attendance
        submit_resp = self.app.post('/attendance/submit_qr_attendance', data={
            'session_id': session_id,
            'token': token,
            '_csrf_token': scan_csrf
        }, follow_redirects=True)

        # Verify attendance was inserted in database
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        cur.execute("SELECT status FROM attendance WHERE reg='2401001' AND session_id=?", (session_id,))
        att_row = cur.fetchone()
        
        # Clean up database records
        cur.execute("DELETE FROM attendance WHERE reg='2401001' AND session_id=?", (session_id,))
        cur.execute("DELETE FROM attendance_sessions WHERE session_id=?", (session_id,))
        conn.commit()
        conn.close()

        self.assertIsNotNone(att_row, "Attendance record should have been created")
        self.assertEqual(att_row[0], 'Present')

    def test_attendance_token_only_flow(self):
        import re
        import sqlite3
        from datetime import datetime

        # 1. Fetch student branch & sem
        conn = sqlite3.connect("students.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT branch, semester FROM students WHERE reg='2401001'")
        stud_row = cur.fetchone()
        student_branch = stud_row['branch']
        student_semester = stud_row['semester']

        # Ensure a timetable slot exists
        cur.execute("SELECT id FROM timetable WHERE branch=? AND semester=? LIMIT 1", (student_branch, student_semester))
        row = cur.fetchone()
        if not row:
            cur.execute("""
                INSERT INTO timetable (branch, semester, day, time_slot, subject, faculty, faculty_id, room)
                VALUES (?, ?, 'Monday', '09:00 - 10:00', 'Data Structures', 'Dr. Mehta', 'mehta', 'Room 101')
            """, (student_branch, student_semester))
            conn.commit()
            cur.execute("SELECT id FROM timetable WHERE branch=? AND semester=? LIMIT 1", (student_branch, student_semester))
            row = cur.fetchone()
        timetable_id = row['id']
        conn.close()

        # 2. Login as admin/teacher to generate session QR/token
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        self.assertTrue(match)
        csrf_token = match.group(1)

        self.app.post('/login', data={
            'user_id': 'admin',
            'password': 'admin123',
            'role': 'admin',
            '_csrf_token': csrf_token
        }, follow_redirects=True)

        # Generate QR Session
        gen_resp = self.app.get(f'/generate_qr_session/{timetable_id}', follow_redirects=True)
        self.assertEqual(gen_resp.status_code, 200)

        # Retrieve the generated token
        conn = sqlite3.connect("students.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT session_id, class_token FROM attendance_sessions WHERE status='active' AND branch=? AND semester=? ORDER BY id DESC LIMIT 1", (student_branch, student_semester))
        sess_row = cur.fetchone()
        conn.close()

        self.assertIsNotNone(sess_row)
        session_id = sess_row['session_id']
        token = sess_row['class_token']

        # 3. Log out and login as student
        self.app.get('/logout')
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        csrf_token = match.group(1)

        # Login as student (Rajesh Kumar)
        student_login_resp = self.app.post('/login', data={
            'user_id': '2401001',
            'password': 'student123',
            'role': 'student',
            '_csrf_token': csrf_token
        }, follow_redirects=True)
        self.assertIn(b'Student Dashboard', student_login_resp.data)

        # Get scan attendance page to obtain CSRF token
        scan_resp = self.app.get('/student/scan_attendance')
        scan_html = scan_resp.data.decode('utf-8')
        match_scan = re.search(r'name="_csrf_token"\s+value="([^"]+)"', scan_html)
        self.assertTrue(match_scan)
        scan_csrf = match_scan.group(1)

        # Clear any existing attendance
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        cur.execute("DELETE FROM attendance WHERE reg='2401001' AND session_id=?", (session_id,))
        conn.commit()
        conn.close()

        # Submit token directly (WITHOUT session_id)
        submit_resp = self.app.post('/attendance/submit_qr_attendance', data={
            'token': token,
            '_csrf_token': scan_csrf
        }, follow_redirects=True)

        # Verify attendance was inserted
        conn = sqlite3.connect("students.db")
        cur = conn.cursor()
        cur.execute("SELECT status FROM attendance WHERE reg='2401001' AND session_id=?", (session_id,))
        att_row = cur.fetchone()
        
        # Clean up database records
        cur.execute("DELETE FROM attendance WHERE reg='2401001' AND session_id=?", (session_id,))
        cur.execute("DELETE FROM attendance_sessions WHERE session_id=?", (session_id,))
        conn.commit()
        conn.close()

        self.assertIsNotNone(att_row, "Attendance record should have been created via token check-in")
        self.assertEqual(att_row[0], 'Present')

    def test_student_scan_attendance_page(self):
        import re
        # Login as student Rajesh Kumar
        get_resp = self.app.get('/login')
        html = get_resp.data.decode('utf-8')
        match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
        self.assertTrue(match, "CSRF token not found in login page HTML")
        csrf_token = match.group(1)

        login_resp = self.app.post('/login', data={
            'user_id': '2401001',
            'password': 'student123',
            'role': 'student',
            '_csrf_token': csrf_token
        }, follow_redirects=True)
        self.assertEqual(login_resp.status_code, 200)

        # Access /student/scan_attendance page
        response = self.app.get('/student/scan_attendance')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Scan QR Attendance', response.data)

    def test_ai_advisor_page_redirect(self):
        # Unauthorized access to /ai_advisor should redirect to /login
        response = self.app.get('/ai_advisor')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.headers.get('Location', ''))

    def test_ai_query_requires_auth(self):
        response = self.app.post('/ai_advisor/query', data={
            'query': 'hello',
            'reg': '2401001'
        })
        self.assertIn(response.status_code, [302, 403, 400])

if __name__ == '__main__':
    unittest.main()
