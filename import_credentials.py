"""
Run this script ONCE to import company credentials from the Excel file.
Usage: python import_credentials.py
"""
import sqlite3
import openpyxl
import os

EXCEL_FILE = r'C:\Users\Admin\Downloads\esipf password.xlsx'
DB_FILE = 'employees.db'

SKIP_LOGINS = {'-', 'to be registered', 'To be registered', None, ''}

def clean(val):
    if val is None:
        return None
    val = str(val).strip()
    if val in ('-', 'to be registered', 'To be registered', ''):
        return None
    return val

def main():
    if not os.path.exists(EXCEL_FILE):
        print(f'ERROR: File not found: {EXCEL_FILE}')
        return

    wb = openpyxl.load_workbook(EXCEL_FILE)
    ws = wb.active

    conn = sqlite3.connect(DB_FILE)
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
    conn.commit()

    # Check if already imported
    existing = conn.execute('SELECT COUNT(*) FROM company_credentials').fetchone()[0]
    if existing > 0:
        answer = input(f'{existing} records already exist. Import anyway and add more? (y/n): ')
        if answer.lower() != 'y':
            print('Import cancelled.')
            conn.close()
            return

    inserted = 0
    skipped = 0

    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        client_name = clean(row[0])
        client_code = clean(row[1])
        pf_login    = clean(row[2])
        pf_password = clean(row[3])
        esi_login   = clean(row[5])
        esi_password= clean(row[6])
        branch      = clean(row[7])

        # Skip blank rows
        if not client_name:
            skipped += 1
            continue

        conn.execute('''
            INSERT INTO company_credentials
            (client_name, client_code, pf_login, pf_password, esi_login, esi_password, branch)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (client_name, client_code, pf_login, pf_password, esi_login, esi_password, branch))
        inserted += 1

    conn.commit()
    conn.close()
    print(f'Done! Imported {inserted} records. Skipped {skipped} blank rows.')

if __name__ == '__main__':
    main()
