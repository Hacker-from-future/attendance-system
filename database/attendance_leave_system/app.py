from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector
from datetime import date

app = Flask(__name__)
app.secret_key = 'dbms_lab_secret_key'

# --- DATABASE CONNECTION ---
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'jagreet_ankit_rajdip',  # <-- Change this to your MySQL password
    'database': 'emp_attendance_db'
}

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

# --- ROUTES ---
@app.route('/')
def index():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT COUNT(*) AS total FROM Employees WHERE status = 'Active'")
    total_employees = cur.fetchone()['total']

    cur.execute("SELECT COUNT(*) AS present FROM Attendance WHERE att_date = CURDATE() AND status IN ('Present', 'Late')")
    present_today = cur.fetchone()['present']

    cur.execute("SELECT COUNT(*) AS pending FROM Leave_Requests WHERE status = 'Pending'")
    pending_leaves = cur.fetchone()['pending']

    cur.execute("""
        SELECT a.*, CONCAT(e.first_name, ' ', e.last_name) AS name, d.dept_name
        FROM Attendance a
        JOIN Employees e ON a.emp_id = e.emp_id
        LEFT JOIN Departments d ON e.dept_id = d.dept_id
        WHERE a.att_date = CURDATE()
        ORDER BY a.attendance_id DESC
    """)
    today_attendance = cur.fetchall()

    cur.close()
    conn.close()
    return render_template('index.html',
                           total_employees=total_employees,
                           present_today=present_today,
                           pending_leaves=pending_leaves,
                           today_attendance=today_attendance,
                           today=date.today())

@app.route('/employees', methods=['GET', 'POST'])
def employees():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if request.method == 'POST':
        try:
            first_name = request.form['first_name']
            last_name = request.form['last_name']
            email = request.form['email']
            role = request.form['role']
            dept_id = request.form['dept_id']
            join_date = request.form['join_date']

            cur.execute("""
                INSERT INTO Employees (first_name, last_name, email, role, dept_id, join_date)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (first_name, last_name, email, role, dept_id, join_date))
            new_emp_id = cur.lastrowid

            # Auto-initialize Leave Balances for the current year
            current_year = date.today().year
            cur.execute("SELECT leave_type_id, max_days_per_year FROM Leave_Types")
            for lt in cur.fetchall():
                cur.execute("""
                    INSERT INTO Leave_Balances (emp_id, leave_type_id, year, total_allocated, days_used)
                    VALUES (%s, %s, %s, %s, 0)
                """, (new_emp_id, lt['leave_type_id'], current_year, lt['max_days_per_year']))

            conn.commit()
            flash('Employee added and leave balances initialized!', 'success')
        except mysql.connector.Error as err:
            conn.rollback()
            flash(f'Database Error: {err.msg}', 'danger')
        return redirect(url_for('employees'))

    cur.execute("""
        SELECT e.*, d.dept_name
        FROM Employees e
        LEFT JOIN Departments d ON e.dept_id = d.dept_id
        ORDER BY e.emp_id ASC
    """)
    emp_list = cur.fetchall()
    cur.execute("SELECT * FROM Departments")
    departments = cur.fetchall()

    cur.close()
    conn.close()
    return render_template('employees.html', employees=emp_list, departments=departments)

@app.route('/attendance', methods=['GET', 'POST'])
def attendance():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if request.method == 'POST':
        try:
            emp_id = request.form['emp_id']
            att_date = request.form['att_date']
            check_in = request.form['check_in'] or None
            check_out = request.form['check_out'] or None
            status = request.form['status']

            cur.execute("""
                INSERT INTO Attendance (emp_id, att_date, check_in, check_out, status)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE check_in=%s, check_out=%s, status=%s
            """, (emp_id, att_date, check_in, check_out, status, check_in, check_out, status))
            conn.commit()
            flash('Attendance recorded successfully!', 'success')
        except mysql.connector.Error as err:
            conn.rollback()
            flash(f'Error: {err.msg}', 'danger')
        return redirect(url_for('attendance'))

    cur.execute("SELECT emp_id, CONCAT(first_name, ' ', last_name) AS name FROM Employees")
    emp_list = cur.fetchall()

    # Fetch from SQL VIEW
    cur.execute("SELECT * FROM Monthly_Attendance_Summary WHERE month_year IS NOT NULL ORDER BY month_year DESC, emp_id ASC")
    summary = cur.fetchall()

    cur.close()
    conn.close()
    return render_template('attendance.html', employees=emp_list, summary=summary, today=date.today())

@app.route('/leaves', methods=['GET', 'POST'])
def leaves():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    if request.method == 'POST':
        try:
            emp_id = request.form['emp_id']
            leave_type_id = request.form['leave_type_id']
            start_date = request.form['start_date']
            end_date = request.form['end_date']
            reason = request.form['reason']

            cur.execute("""
                INSERT INTO Leave_Requests (emp_id, leave_type_id, start_date, end_date, reason)
                VALUES (%s, %s, %s, %s, %s)
            """, (emp_id, leave_type_id, start_date, end_date, reason))
            conn.commit()
            flash('Leave request submitted for approval!', 'success')
        except mysql.connector.Error as err:
            conn.rollback()
            flash(f'Error: {err.msg}', 'danger')
        return redirect(url_for('leaves'))

    cur.execute("""
        SELECT lr.*, CONCAT(e.first_name, ' ', e.last_name) AS emp_name, lt.type_name,
               DATEDIFF(lr.end_date, lr.start_date) + 1 AS total_days
        FROM Leave_Requests lr
        JOIN Employees e ON lr.emp_id = e.emp_id
        JOIN Leave_Types lt ON lr.leave_type_id = lt.leave_type_id
        ORDER BY lr.request_id DESC
    """)
    requests_list = cur.fetchall()

    cur.execute("""
        SELECT lb.*, CONCAT(e.first_name, ' ', e.last_name) AS emp_name, lt.type_name
        FROM Leave_Balances lb
        JOIN Employees e ON lb.emp_id = e.emp_id
        JOIN Leave_Types lt ON lb.leave_type_id = lt.leave_type_id
        WHERE lb.year = YEAR(CURDATE())
        ORDER BY e.emp_id, lt.leave_type_id
    """)
    balances = cur.fetchall()

    cur.execute("SELECT emp_id, CONCAT(first_name, ' ', last_name) AS name FROM Employees")
    emp_list = cur.fetchall()
    cur.execute("SELECT * FROM Leave_Types")
    leave_types = cur.fetchall()

    cur.close()
    conn.close()
    return render_template('leaves.html',
                           requests=requests_list,
                           balances=balances,
                           employees=emp_list,
                           leave_types=leave_types)

@app.route('/leaves/action/<int:req_id>/<string:action>')
def leave_action(req_id, action):
    if action not in ('Approved', 'Rejected'):
        return redirect(url_for('leaves'))
    conn = get_db()
    cur = conn.cursor()
    try:
        # Updating to 'Approved' fires the MySQL AFTER UPDATE trigger automatically!
        cur.execute("UPDATE Leave_Requests SET status = %s WHERE request_id = %s", (action, req_id))
        conn.commit()
        flash(f'Leave request marked as {action}. Balance updated via SQL Trigger!', 'info')
    except mysql.connector.Error as err:
        conn.rollback()
        flash(f'Error: {err.msg}', 'danger')
    finally:
        cur.close()
        conn.close()
    return redirect(url_for('leaves'))

if __name__ == '__main__':
    app.run(debug=True)