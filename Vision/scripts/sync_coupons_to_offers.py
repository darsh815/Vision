"""Sync Coupon rows into Offer/Product_Has_Offer so codes exist in home_offer.

Run from project root:
    python scripts/sync_coupons_to_offers.py
"""
import os
import sys
import django
from datetime import date

# Ensure project root is on sys.path so `vision` package is importable
proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if proj_root not in sys.path:
    sys.path.insert(0, proj_root)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings')
django.setup()

from home.models import Coupon, Offer, Product_Has_Offer
from django.db import transaction


def next_offer_id():
    qs = Offer.objects.all().order_by('-Offer_id').first()
    if qs:
        return qs.Offer_id + 1
    return 1


def sync():
    created = 0
    with transaction.atomic():
        for c in Coupon.objects.all():
            name = c.code.strip()
            if Offer.objects.filter(Offer_Name__iexact=name).exists():
                continue
            sid = c.start_date or date.today()
            eid = c.end_date or date(2099, 12, 31)
            offer = Offer.objects.create(
                Offer_id=next_offer_id(),
                Offer_Name=name,
                Start_Date=sid,
                End_Date=eid,
                Is_Active=bool(c.is_active),
            )
            # For percent coupons, create a Product_Has_Offer entry (no product linked)
            if c.discount_type == 'percent' and c.value:
                Product_Has_Offer.objects.create(
                    Discount=float(c.value),
                    Product=None,
                    Offer=offer,
                )
            created += 1

    print(f"Synced {created} coupon(s) into home_offer")


if __name__ == '__main__':
    sync()
