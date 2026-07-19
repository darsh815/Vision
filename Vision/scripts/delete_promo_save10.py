"""Delete promo code SAVE10 from home_coupon and home_offer (and related Product_Has_Offer rows).

Run from project root:
    python scripts/delete_promo_save10.py
"""
import sqlite3

DB = 'db.sqlite3'
CODE = 'SAVE10'

conn = sqlite3.connect(DB)
cur = conn.cursor()
try:
    # Delete from home_coupon
    cur.execute('SELECT id, code FROM home_coupon WHERE upper(code)=?', (CODE.upper(),))
    coupons = cur.fetchall()
    if coupons:
        print('Found coupon rows:', coupons)
        cur.execute('DELETE FROM home_coupon WHERE upper(code)=?', (CODE.upper(),))
        print('Deleted coupons:', cur.rowcount)
    else:
        print('No coupon rows found for', CODE)

    # Find offers matching Offer_Name
    cur.execute('SELECT Offer_id, Offer_Name FROM home_offer WHERE upper(Offer_Name)=?', (CODE.upper(),))
    offers = cur.fetchall()
    if offers:
        print('Found offers:', offers)
        for offer_id, name in offers:
            # delete related product_has_offer entries
            cur.execute('SELECT id FROM home_product_has_offer WHERE Offer_id=?', (offer_id,))
            phos = cur.fetchall()
            if phos:
                print('Deleting related Product_Has_Offer rows for offer', offer_id, ':', phos)
                cur.execute('DELETE FROM home_product_has_offer WHERE Offer_id=?', (offer_id,))
                print('Deleted product_has_offer rows:', cur.rowcount)
            # delete offer
            cur.execute('DELETE FROM home_offer WHERE Offer_id=?', (offer_id,))
            print('Deleted offer id', offer_id)
    else:
        print('No offers found for', CODE)

    conn.commit()
    print('Database changes committed.')
except Exception as e:
    conn.rollback()
    print('Error:', e)
finally:
    conn.close()
