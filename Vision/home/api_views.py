from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from django.views.decorators.csrf import csrf_exempt
from .models import (
    Product_Category,
    Product_Sub_Category,
    Product_Brand,
    Product,
    Image,
    City,
    Area,
    Supplier,
    Product_Feature,
    Offer,
    Product_Has_Offer,
    Company,
    Coupon,
)

import json
import datetime
from django.views.decorators.http import require_http_methods

def get_dropdown_options(request):
    """Fetch all dropdown options for forms (brands, categories, subcategories)."""
    try:
        brands = Product_Brand.objects.values('Brand_id', 'Brand_Name').order_by('Brand_Name')
        categories = Product_Category.objects.values('Category_id', 'Category_Name').order_by('Category_Name')
        subcategories = Product_Sub_Category.objects.select_related('Category').values(
            'Sub_id', 'Sub_Name', 'Category__Category_id'
        ).order_by('Sub_Name')
        cities = City.objects.values('City_id', 'City_Name').order_by('City_Name')
        areas = Area.objects.select_related('City').values('Area_Pincode', 'Area_Name', 'City__City_id').order_by('Area_Name')
        suppliers = Supplier.objects.values('Supplier_id', 'Supplier_Name').order_by('Supplier_Name')
        products = Product.objects.values('Product_id', 'Product_Description').order_by('Product_id')
        features = Product_Feature.objects.values('Feature_id', 'Frame_Color', 'Frame_Shape').order_by('Feature_id')

        return JsonResponse({
            'success': True,
            'brands': [{'id': b['Brand_id'], 'name': b['Brand_Name']} for b in brands],
            'categories': [{'id': c['Category_id'], 'name': c['Category_Name']} for c in categories],
            'subcategories': [
                {'id': s['Sub_id'], 'name': s['Sub_Name'], 'category_id': s['Category__Category_id']}
                for s in subcategories
            ],
            'cities': [{'id': c['City_id'], 'name': c['City_Name']} for c in cities],
            'areas': [
                {'id': a['Area_Pincode'], 'name': a['Area_Name'], 'city_id': a['City__City_id']}
                for a in areas
            ],
            'suppliers': [{'id': s['Supplier_id'], 'name': s['Supplier_Name']} for s in suppliers],
            'products': [
                {'id': p['Product_id'], 'name': f"#{p['Product_id']} - {p['Product_Description'] or ''}"}
                for p in products
            ],
            'features': [
                {
                    'id': f['Feature_id'],
                    'name': f"#{f['Feature_id']} - {f['Frame_Color'] or ''} {f['Frame_Shape'] or ''}".strip(),
                }
                for f in features
            ],
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

def get_category(request, id):
    try:
        cat = Product_Category.objects.get(pk=id)
        return JsonResponse({
            'id': cat.Category_id,
            'name': cat.Category_Name,
            'products': cat.product_set.count() if hasattr(cat, 'product_set') else 0,
        })
    except Product_Category.DoesNotExist:
        return JsonResponse({'error': 'Not found'}, status=404)

def get_subcategory(request, id):
    try:
        sub = Product_Sub_Category.objects.get(pk=id)
        return JsonResponse({
            'id': sub.Sub_id,
            'name': sub.Sub_Name,
            'category': sub.Category.Category_Name if sub.Category else '',
            'products': sub.product_set.count() if hasattr(sub, 'product_set') else 0,
        })
    except Product_Sub_Category.DoesNotExist:
        return JsonResponse({'error': 'Not found'}, status=404)

def get_brand(request, id):
    try:
        brand = Product_Brand.objects.get(pk=id)
        return JsonResponse({
            'id': brand.Brand_id,
            'name': brand.Brand_Name,
            'products': brand.product_set.count() if hasattr(brand, 'product_set') else 0,
        })
    except Product_Brand.DoesNotExist:
        return JsonResponse({'error': 'Not found'}, status=404)

def get_product(request, id):
    """Fetch complete product data for editing."""
    try:
        product = Product.objects.get(pk=id)
        return JsonResponse({
            'success': True,
            'id': product.Product_id,
            'description': product.Product_Description or '',
            'price': float(product.Product_Price) if product.Product_Price else 0,
            'stock': product.Quantity_In_Stock or 0,
            'brand_id': product.Brand_id.Brand_id if product.Brand_id else '',
            'category_id': product.Sub_id.Category.Category_id if product.Sub_id and product.Sub_id.Category else '',
            'sub_id': product.Sub_id.Sub_id if product.Sub_id else '',
        })
    except Product.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Product not found'}, status=404)

def get_image(request, id):
    try:
        img = Image.objects.get(pk=id)
        return JsonResponse({
            'success': True,
            'image_url': img.Image.url if img.Image else '',
            'product_id': img.Product.Product_id if img.Product else '',
            'product_description': img.Product.Product_Description if img.Product else '',
            'is_primary': getattr(img, 'is_primary', False),
        })
    except Image.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Not found'}, status=404)

def get_offer(request, id):
    """Fetch complete offer data for editing."""
    try:
        print(f"Fetching offer with ID: {id}")
        offer = Offer.objects.get(pk=id)
        print(f"Found offer: {offer.Offer_Name}")
        
        # Get the discount from Product_Has_Offer relationship
        product_offer = offer.product_has_offer_set.first()
        discount = product_offer.Discount if product_offer else 0
        print(f"Discount found: {discount}")
        
        data = {
            'id': offer.Offer_id,
            'offer_name': offer.Offer_Name or '',
            'discount': float(discount) if discount else 0,
            'start_date': offer.Start_Date.strftime('%Y-%m-%d') if offer.Start_Date else '',
            'end_date': offer.End_Date.strftime('%Y-%m-%d') if offer.End_Date else '',
            'is_active': offer.Is_Active if hasattr(offer, 'Is_Active') else True,
        }
        
        print(f"API returning offer data: {data}")
        
        return JsonResponse({
            'success': True,
            'data': data
        })
    except Offer.DoesNotExist:
        print(f"Offer {id} not found")
        return JsonResponse({'success': False, 'error': 'Offer not found'}, status=404)
    except Exception as e:
        print(f"Error in get_offer: {str(e)}")
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@require_http_methods(["GET"])
def get_company(request, id):
    """Fetch complete company data for editing."""
    try:
        print(f"Fetching company with ID: {id}")
        company = Company.objects.select_related('Area_Pincode').get(pk=id)
        print(f"Found company: {company.Company_Name}")
        
        # Handle Company_Mobile which is IntegerField
        company_mobile = str(company.Company_Mobile) if company.Company_Mobile else ''
        
        data = {
            'id': company.Company_id,
            'company_name': company.Company_Name or '',
            'company_mobile': company_mobile,
            'company_address': company.Company_Address or '',
            'company_email': company.Company_Email or '',
            'gst_no': company.GST_No or '',
            'area_pincode': company.Area_Pincode.Area_Pincode if company.Area_Pincode else '',
        }
        
        print(f"API returning company data: {data}")
        
        return JsonResponse({
            'success': True,
            'data': data
        })
    except Company.DoesNotExist:
        print(f"Company {id} not found")
        return JsonResponse({'success': False, 'error': 'Company not found'}, status=404)
    except Exception as e:
        print(f"Error in get_company: {str(e)}")
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_http_methods(["POST"])
def apply_coupon(request):
    """Validate a coupon code from DB and return discount + new totals.
    Expects JSON body: { code, subtotal, shipping, gst_rate }
    """
    try:
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
        except Exception:
            payload = request.POST

        code = (payload.get('code') or '').strip()
        if not code:
            return JsonResponse({'success': False, 'error': 'Missing code'}, status=400)

        subtotal = float(payload.get('subtotal') or 0)
        shipping = float(payload.get('shipping') or 0)
        gst_rate = float(payload.get('gst_rate') or 0)

        today = datetime.date.today()
        # First try Coupon table (explicit promocodes)
        try:
            coupon = Coupon.objects.get(code__iexact=code, is_active=True)
            if coupon.start_date and coupon.start_date > today:
                return JsonResponse({'success': False, 'error': 'Coupon not yet active'}, status=400)
            if coupon.end_date and coupon.end_date < today:
                return JsonResponse({'success': False, 'error': 'Coupon expired'}, status=400)

            discount_amount = 0
            shipping_after = shipping
            if coupon.discount_type == 'percent':
                discount_amount = round(subtotal * (coupon.value / 100.0))
            elif coupon.discount_type == 'flat':
                discount_amount = round(coupon.value)
            elif coupon.discount_type == 'shipping':
                # coupon.value can be used to indicate shipping cost after discount (0 for free shipping)
                shipping_after = float(coupon.value or 0)
                discount_amount = 0
            source = 'coupon'
        except Coupon.DoesNotExist:
            # Fallback: check Offer table (some offers may be used as promo codes via Offer_Name)
            try:
                offer = Offer.objects.get(Offer_Name__iexact=code, Is_Active=True)
                # Offer model uses Start_Date / End_Date field names
                if getattr(offer, 'Start_Date', None) and offer.Start_Date > today:
                    return JsonResponse({'success': False, 'error': 'Offer not yet active'}, status=400)
                if getattr(offer, 'End_Date', None) and offer.End_Date < today:
                    return JsonResponse({'success': False, 'error': 'Offer expired'}, status=400)

                # Find a product-level discount tied to this offer
                product_offer = Product_Has_Offer.objects.filter(Offer=offer).first()
                if product_offer and product_offer.Discount:
                    # Treat product-level discount as percentage off subtotal (best-effort)
                    discount_amount = round(subtotal * (product_offer.Discount / 100.0))
                    shipping_after = shipping
                else:
                    discount_amount = 0
                    shipping_after = shipping
                source = 'offer'
            except Offer.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Invalid or expired promo code'}, status=404)

        new_subtotal = max(0, subtotal - discount_amount)
        gst_amount = round(new_subtotal * (gst_rate / 100.0))
        total = round(new_subtotal + gst_amount + shipping_after)

        # Prepare response (include source to indicate whether code came from Coupon or Offer)
        resp = {
            'success': True,
            'code': code,
            'source': source,
            'discount_amount': discount_amount,
            'shipping': shipping_after,
            'new_subtotal': new_subtotal,
            'gst': gst_amount,
            'total': total,
        }
        # If source was coupon, include coupon metadata
        if source == 'coupon':
            resp.update({'type': coupon.discount_type, 'raw_value': float(coupon.value)})
        else:
            resp.update({'type': 'offer', 'raw_value': float(product_offer.Discount) if product_offer else 0, 'offer_id': offer.Offer_id})

        return JsonResponse(resp)

    except Coupon.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Invalid or expired coupon'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_http_methods(["GET"])
def active_coupons(request):
    """Return currently active coupon codes and metadata."""
    try:
        today = datetime.date.today()
        coupons = Coupon.objects.filter(is_active=True).filter(
            Q(start_date__lte=today) | Q(start_date__isnull=True),
            Q(end_date__gte=today) | Q(end_date__isnull=True)
        )
        data = [
            {'code': c.code, 'type': c.discount_type, 'value': float(c.value), 'source': 'coupon'} for c in coupons
        ]
        # Include active offers as possible promo codes (use Offer_Name)
        offers = Offer.objects.filter(Is_Active=True).filter(
            Q(Start_Date__lte=today) | Q(Start_Date__isnull=True),
            Q(End_Date__gte=today) | Q(End_Date__isnull=True)
        )
        for o in offers:
            # find product-level discount if any
            po = Product_Has_Offer.objects.filter(Offer=o).first()
            val = float(po.Discount) if po and po.Discount else 0
            data.append({'code': o.Offer_Name, 'type': 'offer', 'value': val, 'source': 'offer'})
        return JsonResponse({'success': True, 'coupons': data})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
