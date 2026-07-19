import sqlite3
import os

DB = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'db.sqlite3'))
if not os.path.exists(DB):
    print('Database not found at', DB)
    raise SystemExit(1)

con = sqlite3.connect(DB)
cur = con.cursor()
try:
    cur.execute('SELECT id, code, discount_type, value, is_active, start_date, end_date FROM home_coupon')
    rows = cur.fetchall()
    if not rows:
        print('No coupons found')
    else:
        print('id | code | type | value | is_active | start_date | end_date')
        print('-'*70)
        for r in rows:
            print(' | '.join(str(x) if x is not None else 'NULL' for x in r))
except sqlite3.OperationalError as e:
    print('SQL error:', e)
finally:
    con.close()
