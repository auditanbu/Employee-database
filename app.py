from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3
import json
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'empdb_secret_2024')

# On Railway, store DB in the mounted volume at /data; locally use current folder
_data_dir = os.environ.get('DATA_DIR', '.')
os.makedirs(_data_dir, exist_ok=True)
DB = os.path.join(_data_dir, 'employees.db')

@app.template_filter('fdate')
def fdate(d):
    """Convert YYYY-MM-DD (or YYYY-MM-DDTHH:MM) to DD/MM/YYYY for display."""
    if not d:
        return '—'
    s = str(d)
    if len(s) >= 10 and s[4] == '-' and s[7] == '-':
        return s[8:10] + '/' + s[5:7] + '/' + s[:4]
    return s

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client TEXT,
                name TEXT NOT NULL,
                aadhaar_number TEXT,
                esi_eligibility TEXT DEFAULT 'No',
                esi_no TEXT,
                pf_eligibility TEXT DEFAULT 'No',
                uan TEXT,
                pf_no TEXT,
                designation TEXT,
                status TEXT DEFAULT 'Active',
                date_of_joining TEXT,
                date_of_leaving TEXT,
                date_of_birth TEXT,
                mobile_number TEXT,
                gender TEXT,
                relation TEXT,
                father_husband_name TEXT,
                relation_dob TEXT,
                marital_status TEXT,
                address TEXT,
                pan TEXT,
                account_name TEXT,
                account_number TEXT,
                ifsc TEXT,
                father_name TEXT,
                father_dob TEXT,
                mother_name TEXT,
                mother_dob TEXT,
                spouse_name TEXT,
                spouse_dob TEXT,
                child_name TEXT,
                child_dob TEXT,
                children TEXT DEFAULT '[]',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        try:
            conn.execute("ALTER TABLE employees ADD COLUMN children TEXT DEFAULT '[]'")
        except Exception:
            pass
        try:
            conn.execute("ALTER TABLE employees ADD COLUMN client_code TEXT")
        except Exception:
            pass
        for col in [
            "esi_id_number TEXT",
            "esi_dispensary TEXT",
            "esi_dispensary_address TEXT",
            "family_dispensary TEXT",
            "family_dispensary_address TEXT",
            "esi_date_of_joining TEXT",
            "esi_nominee_name TEXT",
            "esi_nominee_relation TEXT",
            "aadhaar_linked_esi TEXT DEFAULT 'No'",
            "esi_registered_on TEXT",
            "esi_family_members TEXT DEFAULT '[]'",
        ]:
            try:
                conn.execute(f"ALTER TABLE employees ADD COLUMN {col}")
            except Exception:
                pass
        conn.execute('''
            CREATE TABLE IF NOT EXISTS company_credentials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT NOT NULL,
                client_code TEXT,
                pf_login TEXT,
                pf_password TEXT,
                esi_login TEXT,
                esi_password TEXT,
                branch TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

# ── Dashboard ──────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    search = request.args.get('search', '').strip()
    client_filter = request.args.get('client', '').strip()
    status_filter = request.args.get('status', '').strip()
    month_filter = request.args.get('month', '').strip()
    year_filter = request.args.get('year', '').strip()

    query = 'SELECT * FROM employees WHERE 1=1'
    params = []

    if search:
        query += ' AND (name LIKE ? OR aadhaar_number LIKE ? OR mobile_number LIKE ?)'
        params += [f'%{search}%', f'%{search}%', f'%{search}%']
    if client_filter:
        query += ' AND client = ?'
        params.append(client_filter)
    if status_filter:
        query += ' AND status = ?'
        params.append(status_filter)
    if month_filter:
        query += " AND strftime('%m', date_of_joining) = ?"
        params.append(month_filter.zfill(2))
    if year_filter:
        query += " AND strftime('%Y', date_of_joining) = ?"
        params.append(year_filter)

    query += ' ORDER BY date_of_joining DESC, created_at DESC'

    with get_db() as conn:
        employees = conn.execute(query, params).fetchall()
        clients = [r['client'] for r in conn.execute(
            'SELECT DISTINCT client FROM employees WHERE client IS NOT NULL AND client != "" ORDER BY client'
        ).fetchall()]
        years = [r[0] for r in conn.execute(
            "SELECT DISTINCT strftime('%Y', date_of_joining) as yr FROM employees "
            "WHERE date_of_joining IS NOT NULL ORDER BY yr DESC"
        ).fetchall() if r[0]]

    stats = {}
    with get_db() as conn:
        stats['total'] = conn.execute('SELECT COUNT(*) FROM employees').fetchone()[0]
        stats['esi_pending'] = conn.execute(
            "SELECT COUNT(*) FROM employees WHERE esi_eligibility='Yes' AND (esi_no IS NULL OR esi_no='')"
        ).fetchone()[0]
        stats['uan_pending'] = conn.execute(
            "SELECT COUNT(*) FROM employees WHERE pf_eligibility='Yes' AND "
            "(uan IS NULL OR uan='' OR pf_no IS NULL OR pf_no='')"
        ).fetchone()[0]
        stats['active'] = conn.execute("SELECT COUNT(*) FROM employees WHERE status='Active'").fetchone()[0]

    return render_template('index.html', employees=employees, stats=stats,
                           clients=clients, search=search,
                           client_filter=client_filter, status_filter=status_filter,
                           month_filter=month_filter, year_filter=year_filter,
                           years=years)

# ── Add Employee ───────────────────────────────────────────────────────────────
@app.route('/add', methods=['GET', 'POST'])
def add_employee():
    if request.method == 'POST':
        data = request.form
        child_names = request.form.getlist('child_name[]')
        child_dobs = request.form.getlist('child_dob[]')
        child_relations = request.form.getlist('child_relation[]')
        children = [
            {'name': n.strip(), 'dob': d or '', 'relation': r or ''}
            for n, d, r in zip(child_names, child_dobs, child_relations) if n.strip()
        ]
        with get_db() as conn:
            conn.execute('''
                INSERT INTO employees (
                    client_code, client, name, aadhaar_number, esi_eligibility, pf_eligibility,
                    designation, status, date_of_joining, date_of_leaving, date_of_birth,
                    mobile_number, gender, relation, father_husband_name,
                    marital_status, address, pan, account_name, account_number, ifsc,
                    father_name, father_dob, mother_name, mother_dob,
                    spouse_name, spouse_dob, children
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ''', (
                data.get('client_code'), data.get('client'), data.get('name'), data.get('aadhaar_number'),
                data.get('esi_eligibility', 'No'), data.get('pf_eligibility', 'No'),
                data.get('designation'), data.get('status', 'Active'),
                data.get('date_of_joining') or None, data.get('date_of_leaving') or None,
                data.get('date_of_birth') or None, data.get('mobile_number'),
                data.get('gender'), data.get('relation'), data.get('father_husband_name'),
                data.get('marital_status'),
                data.get('address'), data.get('pan'), data.get('account_name'),
                data.get('account_number'), data.get('ifsc'),
                data.get('father_name'), data.get('father_dob') or None,
                data.get('mother_name'), data.get('mother_dob') or None,
                data.get('spouse_name'), data.get('spouse_dob') or None,
                json.dumps(children),
            ))
        flash('Employee added successfully!', 'success')
        return redirect(url_for('index'))
    with get_db() as conn:
        client_options = conn.execute(
            'SELECT client_code, client_name FROM company_credentials '
            'WHERE client_code IS NOT NULL GROUP BY client_code ORDER BY client_code'
        ).fetchall()
    client_map = {r['client_code']: r['client_name'] for r in client_options}
    return render_template('add_employee.html', client_map=client_map)

# ── Edit Employee ──────────────────────────────────────────────────────────────
@app.route('/edit/<int:emp_id>', methods=['GET', 'POST'])
def edit_employee(emp_id):
    with get_db() as conn:
        emp = conn.execute('SELECT * FROM employees WHERE id=?', (emp_id,)).fetchone()
    if not emp:
        flash('Employee not found.', 'danger')
        return redirect(url_for('index'))

    if request.method == 'POST':
        data = request.form
        child_names = request.form.getlist('child_name[]')
        child_dobs = request.form.getlist('child_dob[]')
        child_relations = request.form.getlist('child_relation[]')
        children = [
            {'name': n.strip(), 'dob': d or '', 'relation': r or ''}
            for n, d, r in zip(child_names, child_dobs, child_relations) if n.strip()
        ]
        with get_db() as conn:
            conn.execute('''
                UPDATE employees SET
                    client_code=?, client=?, name=?, aadhaar_number=?, esi_eligibility=?, pf_eligibility=?,
                    designation=?, status=?, date_of_joining=?, date_of_leaving=?, date_of_birth=?,
                    mobile_number=?, gender=?, relation=?, father_husband_name=?,
                    marital_status=?, address=?, pan=?, account_name=?, account_number=?, ifsc=?,
                    father_name=?, father_dob=?, mother_name=?, mother_dob=?,
                    spouse_name=?, spouse_dob=?, children=?
                WHERE id=?
            ''', (
                data.get('client_code'), data.get('client'), data.get('name'), data.get('aadhaar_number'),
                data.get('esi_eligibility', 'No'), data.get('pf_eligibility', 'No'),
                data.get('designation'), data.get('status', 'Active'),
                data.get('date_of_joining') or None, data.get('date_of_leaving') or None,
                data.get('date_of_birth') or None, data.get('mobile_number'),
                data.get('gender'), data.get('relation'), data.get('father_husband_name'),
                data.get('marital_status'),
                data.get('address'), data.get('pan'), data.get('account_name'),
                data.get('account_number'), data.get('ifsc'),
                data.get('father_name'), data.get('father_dob') or None,
                data.get('mother_name'), data.get('mother_dob') or None,
                data.get('spouse_name'), data.get('spouse_dob') or None,
                json.dumps(children),
                emp_id
            ))
        flash('Employee updated successfully!', 'success')
        return redirect(url_for('index'))

    children = json.loads(emp['children'] or '[]')
    with get_db() as conn:
        client_options = conn.execute(
            'SELECT client_code, client_name FROM company_credentials '
            'WHERE client_code IS NOT NULL GROUP BY client_code ORDER BY client_code'
        ).fetchall()
    client_map = {r['client_code']: r['client_name'] for r in client_options}
    return render_template('edit_employee.html', emp=emp, children=children, client_map=client_map)

# ── Delete Employee ────────────────────────────────────────────────────────────
@app.route('/delete/<int:emp_id>', methods=['POST'])
def delete_employee(emp_id):
    with get_db() as conn:
        conn.execute('DELETE FROM employees WHERE id=?', (emp_id,))
    flash('Employee deleted.', 'warning')
    return redirect(url_for('index'))

# ── ESI Creation ───────────────────────────────────────────────────────────────
@app.route('/esi')
def esi_creation():
    with get_db() as conn:
        pending = conn.execute(
            "SELECT * FROM employees WHERE esi_eligibility='Yes' AND (esi_no IS NULL OR esi_no='') ORDER BY name"
        ).fetchall()
        done = conn.execute(
            "SELECT * FROM employees WHERE esi_eligibility='Yes' AND esi_no IS NOT NULL AND esi_no!='' ORDER BY name"
        ).fetchall()
    return render_template('esi_creation.html', pending=pending, done=done)

@app.route('/esi/assign', methods=['POST'])
def assign_esi():
    emp_id = request.form.get('emp_id')
    esi_no = request.form.get('esi_no', '').strip()
    if not esi_no:
        flash('Please enter an ESI number.', 'danger')
        return redirect(url_for('esi_creation'))
    with get_db() as conn:
        conn.execute('UPDATE employees SET esi_no=? WHERE id=?', (esi_no, emp_id))
    flash('ESI number assigned successfully!', 'success')
    return redirect(url_for('esi_creation'))

@app.route('/esi/bulk', methods=['POST'])
def bulk_assign_esi():
    assignments = request.form.to_dict()
    with get_db() as conn:
        for key, value in assignments.items():
            if key.startswith('esi_') and value.strip():
                emp_id = key.replace('esi_', '')
                conn.execute('UPDATE employees SET esi_no=? WHERE id=?', (value.strip(), emp_id))
    flash('ESI numbers saved successfully!', 'success')
    return redirect(url_for('esi_creation'))

# ── UAN Creation ───────────────────────────────────────────────────────────────
@app.route('/uan')
def uan_creation():
    active_tab = 'step1'  # kept for backward compat, not used in template
    with get_db() as conn:
        step1_pending = conn.execute(
            "SELECT * FROM employees WHERE pf_eligibility='Yes' AND (uan IS NULL OR uan='') ORDER BY name"
        ).fetchall()
        step2_pending = conn.execute(
            "SELECT * FROM employees WHERE uan IS NOT NULL AND uan!='' AND (pf_no IS NULL OR pf_no='') ORDER BY name"
        ).fetchall()
        done = conn.execute(
            "SELECT * FROM employees WHERE uan IS NOT NULL AND uan!='' AND pf_no IS NOT NULL AND pf_no!='' ORDER BY name"
        ).fetchall()
    return render_template('uan_creation.html',
                           step1_pending=step1_pending,
                           step2_pending=step2_pending,
                           done=done,
                           active_tab=active_tab)

@app.route('/uan/assign', methods=['POST'])
def assign_uan():
    emp_id = request.form.get('emp_id')
    uan = request.form.get('uan', '').strip()
    if not uan:
        flash('Please enter a UAN number.', 'danger')
        return redirect(url_for('uan_creation'))
    with get_db() as conn:
        conn.execute('UPDATE employees SET uan=? WHERE id=?', (uan, emp_id))
    flash('UAN assigned successfully!', 'success')
    return redirect(url_for('uan_creation'))

@app.route('/uan/bulk', methods=['POST'])
def bulk_assign_uan():
    assignments = request.form.to_dict()
    with get_db() as conn:
        for key, value in assignments.items():
            if key.startswith('uan_') and value.strip():
                emp_id = key.replace('uan_', '')
                conn.execute('UPDATE employees SET uan=? WHERE id=?', (value.strip(), emp_id))
    flash('UAN numbers saved successfully!', 'success')
    return redirect(url_for('uan_creation'))

@app.route('/uan/assign_pf', methods=['POST'])
def assign_pf():
    emp_id = request.form.get('emp_id')
    pf_no = request.form.get('pf_no', '').strip()
    if not pf_no:
        flash('Please enter a PF number.', 'danger')
        return redirect(url_for('uan_creation'))
    with get_db() as conn:
        conn.execute('UPDATE employees SET pf_no=? WHERE id=?', (pf_no, emp_id))
    flash('PF number assigned successfully!', 'success')
    return redirect(url_for('uan_creation', tab='step2'))

@app.route('/uan/bulk_pf', methods=['POST'])
def bulk_assign_pf():
    assignments = request.form.to_dict()
    with get_db() as conn:
        for key, value in assignments.items():
            if key.startswith('pf_') and value.strip():
                emp_id = key.replace('pf_', '')
                conn.execute('UPDATE employees SET pf_no=? WHERE id=?', (value.strip(), emp_id))
    flash('PF numbers saved successfully!', 'success')
    return redirect(url_for('uan_creation', tab='step2'))

# ── View Employee ──────────────────────────────────────────────────────────────
@app.route('/view/<int:emp_id>')
def view_employee(emp_id):
    with get_db() as conn:
        emp = conn.execute('SELECT * FROM employees WHERE id=?', (emp_id,)).fetchone()
    if not emp:
        flash('Employee not found.', 'danger')
        return redirect(url_for('index'))
    children = json.loads(emp['children'] or '[]')
    return render_template('view_employee.html', emp=emp, children=children)

# ── ESI Application Form ───────────────────────────────────────────────────────
@app.route('/esi/form/<int:emp_id>', methods=['GET', 'POST'])
def esi_form(emp_id):
    with get_db() as conn:
        emp = conn.execute('SELECT * FROM employees WHERE id=?', (emp_id,)).fetchone()
    if not emp:
        flash('Employee not found.', 'danger')
        return redirect(url_for('esi_creation'))

    if request.method == 'POST':
        d = request.form
        esi_no = d.get('esi_no', '').strip()
        # Build family members JSON from dynamic form rows
        fm_names     = d.getlist('fm_name[]')
        fm_dobs      = d.getlist('fm_dob[]')
        fm_relations = d.getlist('fm_relation[]')
        esi_family = [
            {'name': n.strip(), 'dob': b or '', 'relation': r or ''}
            for n, b, r in zip(fm_names, fm_dobs, fm_relations) if n.strip()
        ]
        with get_db() as conn:
            conn.execute('''
                UPDATE employees SET
                    esi_dispensary=?, esi_dispensary_address=?,
                    family_dispensary=?, family_dispensary_address=?,
                    esi_date_of_joining=?, esi_nominee_name=?, esi_nominee_relation=?,
                    aadhaar_linked_esi=?, esi_registered_on=?, esi_no=?,
                    esi_family_members=?
                WHERE id=?
            ''', (
                d.get('esi_dispensary'), d.get('esi_dispensary_address'),
                d.get('family_dispensary'), d.get('family_dispensary_address'),
                d.get('esi_date_of_joining') or None, d.get('esi_nominee_name'),
                d.get('esi_nominee_relation'), d.get('aadhaar_linked_esi', 'No'),
                d.get('esi_registered_on') or None,
                esi_no or None, json.dumps(esi_family), emp_id
            ))
        flash(f'ESI form saved{"  —  ESI No. " + esi_no + " assigned." if esi_no else "."}', 'success')
        return redirect(url_for('esi_creation'))

    # Fetch ESI credentials from company_credentials for this client
    esi_creds = None
    if emp['client_code']:
        with get_db() as conn:
            esi_creds = conn.execute(
                "SELECT esi_login, esi_password, branch FROM company_credentials "
                "WHERE client_code=? AND esi_login IS NOT NULL ORDER BY id LIMIT 1",
                (emp['client_code'],)
            ).fetchone()

    children = json.loads(emp['children'] or '[]')
    esi_family = json.loads(emp['esi_family_members'] or '[]')
    # If no saved ESI family yet, pre-populate from employee record
    if not esi_family:
        if emp['father_name']:
            esi_family.append({'name': emp['father_name'], 'dob': emp['father_dob'] or '', 'relation': 'Father'})
        if emp['mother_name']:
            esi_family.append({'name': emp['mother_name'], 'dob': emp['mother_dob'] or '', 'relation': 'Mother'})
        if emp['spouse_name']:
            esi_family.append({'name': emp['spouse_name'], 'dob': emp['spouse_dob'] or '', 'relation': 'Spouse'})
        for ch in children:
            esi_family.append({'name': ch['name'], 'dob': ch.get('dob', ''), 'relation': ch.get('relation', 'Son')})
    from datetime import date
    today = date.today().isoformat()
    return render_template('esi_form.html', emp=emp, esi_creds=esi_creds,
                           children=children, esi_family=esi_family, today=today)

# ── Company Credentials ────────────────────────────────────────────────────────
@app.route('/credentials')
def credentials():
    search = request.args.get('search', '').strip()
    client_filter = request.args.get('client', '').strip()
    branch_filter = request.args.get('branch', '').strip()

    query = 'SELECT * FROM company_credentials WHERE 1=1'
    params = []

    if search:
        query += ' AND (client_name LIKE ? OR client_code LIKE ? OR pf_login LIKE ? OR esi_login LIKE ?)'
        params += [f'%{search}%'] * 4
    if client_filter:
        query += ' AND client_code = ?'
        params.append(client_filter)
    if branch_filter:
        query += ' AND branch = ?'
        params.append(branch_filter)

    query += ' ORDER BY client_name, branch'

    with get_db() as conn:
        creds = conn.execute(query, params).fetchall()
        clients = [r[0] for r in conn.execute(
            'SELECT DISTINCT client_code FROM company_credentials WHERE client_code IS NOT NULL ORDER BY client_code'
        ).fetchall()]
        branches = [r[0] for r in conn.execute(
            'SELECT DISTINCT branch FROM company_credentials WHERE branch IS NOT NULL AND branch != "" ORDER BY branch'
        ).fetchall()]

    return render_template('credentials.html', creds=creds, clients=clients,
                           branches=branches, search=search,
                           client_filter=client_filter, branch_filter=branch_filter)

@app.route('/credentials/add', methods=['GET', 'POST'])
def add_credential():
    if request.method == 'POST':
        d = request.form
        def clean(v):
            v = (v or '').strip()
            return None if v in ('', '-') else v
        with get_db() as conn:
            conn.execute('''
                INSERT INTO company_credentials
                (client_name, client_code, pf_login, pf_password, esi_login, esi_password, branch)
                VALUES (?,?,?,?,?,?,?)
            ''', (d.get('client_name'), d.get('client_code'),
                  clean(d.get('pf_login')), clean(d.get('pf_password')),
                  clean(d.get('esi_login')), clean(d.get('esi_password')),
                  clean(d.get('branch'))))
        flash('Credential added successfully!', 'success')
        return redirect(url_for('credentials'))
    return render_template('credential_form.html', cred=None, title='Add Company Login')

@app.route('/credentials/edit/<int:cred_id>', methods=['GET', 'POST'])
def edit_credential(cred_id):
    with get_db() as conn:
        cred = conn.execute('SELECT * FROM company_credentials WHERE id=?', (cred_id,)).fetchone()
    if not cred:
        flash('Record not found.', 'danger')
        return redirect(url_for('credentials'))
    if request.method == 'POST':
        d = request.form
        def clean(v):
            v = (v or '').strip()
            return None if v in ('', '-') else v
        with get_db() as conn:
            conn.execute('''
                UPDATE company_credentials
                SET client_name=?, client_code=?, pf_login=?, pf_password=?,
                    esi_login=?, esi_password=?, branch=?
                WHERE id=?
            ''', (d.get('client_name'), d.get('client_code'),
                  clean(d.get('pf_login')), clean(d.get('pf_password')),
                  clean(d.get('esi_login')), clean(d.get('esi_password')),
                  clean(d.get('branch')), cred_id))
        flash('Credential updated successfully!', 'success')
        return redirect(url_for('credentials'))
    return render_template('credential_form.html', cred=cred, title='Edit Company Login')

@app.route('/credentials/delete/<int:cred_id>', methods=['POST'])
def delete_credential(cred_id):
    with get_db() as conn:
        conn.execute('DELETE FROM company_credentials WHERE id=?', (cred_id,))
    flash('Credential deleted.', 'warning')
    return redirect(url_for('credentials'))

# Always initialise DB — runs under both gunicorn and direct python
init_db()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
