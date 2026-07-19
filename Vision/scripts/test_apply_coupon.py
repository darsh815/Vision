"""Test apply_coupon view by calling it directly via RequestFactory."""
import os
import sys
import django
from django.test import RequestFactory

proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if proj_root not in sys.path:
    sys.path.insert(0, proj_root)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings')
django.setup()

from home.api_views import apply_coupon
import json
from home.models import Offer, Product_Has_Offer
import datetime

def call(code, subtotal=1000, shipping=50, gst_rate=18):
    rf = RequestFactory()
    payload = json.dumps({'code': code, 'subtotal': subtotal, 'shipping': shipping, 'gst_rate': gst_rate})
    req = rf.post('/api/apply-coupon/', data=payload, content_type='application/json')
    resp = apply_coupon(req)
    print('status:', getattr(resp, 'status_code', 'n/a'))
    try:
        print('content:', resp.content.decode('utf-8'))
    except Exception:
        print(resp)

if __name__ == '__main__':
    # ensure a pure Offer (not Coupon) exists for code TESTOFF for testing
    code = 'TESTOFF'
    if not Offer.objects.filter(Offer_Name__iexact=code).exists():
        o = Offer.objects.create(Offer_id=(Offer.objects.order_by('-Offer_id').first().Offer_id+1 if Offer.objects.exists() else 1), Offer_Name=code, Start_Date=datetime.date.today(), End_Date=datetime.date(2099,12,31), Is_Active=True)
        Product_Has_Offer.objects.create(Discount=5.0, Product=None, Offer=o)
    call('TESTOFF')
    call('SAVE10')
