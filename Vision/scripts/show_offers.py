"""Print rows from home_offer table (sqlite3)."""
import sqlite3

conn = sqlite3.connect('db.sqlite3')
cur = conn.cursor()
try:
    cur.execute('SELECT Offer_id, Offer_Name, Start_Date, End_Date, Is_Active FROM home_offer')
    rows = cur.fetchall()
    print('home_offer rows:')
    for r in rows:
        print(r)
except Exception as e:
    print('error', e)
finally:
    conn.close()
