from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from .models import Image, Product
import json

# Helper function to check if user has valid client session (not admin-only)
def is_valid_client_session(request):
    """Check if user is authenticated with a client session (not admin-only session)."""
    if not request.user.is_authenticated:
        return True  # Guest users are valid for client side
    
    # If logged in, check it's not an admin-only session
    if request.session.get('is_admin_session') and not request.session.get('is_client_session'):
        return False
    
    return True

# Delete a single product image by its ID
@csrf_exempt
@require_POST
def delete_product_image(request):
    try:
        data = json.loads(request.body)
        image_id = data.get('image_id')
        if image_id is None:
            return JsonResponse({'error': 'image_id is required'}, status=400)
        try:
            image_id = int(image_id)
        except (ValueError, TypeError):
            return JsonResponse({'error': 'image_id must be an integer'}, status=400)

        try:
            image = Image.objects.get(Image_id=image_id)
        except Image.DoesNotExist:
            return JsonResponse({'error': 'Image not found'}, status=404)

        image.delete()
        return JsonResponse({'success': True, 'deleted_image_id': image_id})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def api_create_image(request):
    try:
        if request.method != 'POST':
            return JsonResponse({'error': 'POST method required'}, status=405)

        if 'image' not in request.FILES:
            return JsonResponse({'error': 'No image file provided'}, status=400)

        image_file = request.FILES['image']
        product_id = request.POST.get('product_id')

        if not product_id:
            return JsonResponse({'error': 'product_id is required'}, status=400)

        try:
            product = Product.objects.get(Product_id=product_id)
        except Product.DoesNotExist:
            return JsonResponse({'error': 'Product not found'}, status=404)

        image = Image.objects.create(
            Product=product,
            Image=image_file
        )

        return JsonResponse({
            'success': True,
            'image_id': image.Image_id,
            'image_url': image.Image.url
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
@require_POST
def api_update_image(request, id):
    """API endpoint to update an existing product image"""
    try:
        try:
            image = Image.objects.get(Image_id=id)
        except Image.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Image not found'}, status=404)

        # Update image file if provided
        if 'image' in request.FILES:
            image_file = request.FILES['image']
            # Delete old image file if it exists
            if image.Image:
                image.Image.delete()
            image.Image = image_file

        # Update is_primary if provided
        if 'is_primary' in request.POST:
            image.Is_Primary = request.POST.get('is_primary') == 'on' or request.POST.get('is_primary') == 'true'

        image.save()

        return JsonResponse({
            'success': True,
            'message': 'Image updated successfully',
            'image_id': image.Image_id,
            'image_url': image.Image.url if image.Image else None
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)

def verify_otp(request):
    """Validate the email OTP set during forgot_password."""
    email = request.session.get('otp_email')
    if not email:
        return render(request, 'verify_otp.html', {'error': 'Session expired. Please start again.'})

    try:
        user = User.objects.get(email=email)
        profile = Profile.objects.get(user=user)
    except (User.DoesNotExist, Profile.DoesNotExist):
        messages.error(request, 'Session expired. Please start again.')
        return redirect('forgot_password')

    # Check if user is locked out
    if profile.otp_locked_until and timezone.now() < profile.otp_locked_until:
        remaining = profile.otp_locked_until - timezone.now()
        minutes = int(remaining.total_seconds() // 60) + 1
        messages.error(request, f'Account locked due to too many failed attempts. Please try again in {minutes} minute(s).')
        return redirect('forgot_password')

    if request.method == 'POST':
        otp = (request.POST.get('otp') or '').strip()
        if not otp:
            messages.error(request, 'Please enter the OTP.')
            return render(request, 'verify_otp.html', {'email': email})

        # Validate expiry (10 minutes)
        if not profile.otp_created or timezone.now() - profile.otp_created > timedelta(minutes=10):
            messages.error(request, 'OTP expired. Please request a new one.')
            return redirect('forgot_password')

        # Check attempt limit (maximum 4 attempts)
        if profile.otp_attempts >= 4:
            # Lock account for 20 minutes
            profile.otp_locked_until = timezone.now() + timedelta(minutes=20)
            profile.save(update_fields=['otp_locked_until'])
            messages.error(request, 'Too many failed attempts. Account locked for 20 minutes.')
            return redirect('forgot_password')

        # Check code match
        if otp != (profile.otp_code or ''):
            profile.otp_attempts += 1
            
            # Check if this is the 4th failed attempt
            if profile.otp_attempts >= 4:
                profile.otp_locked_until = timezone.now() + timedelta(minutes=20)
                profile.save(update_fields=['otp_attempts', 'otp_locked_until'])
                messages.error(request, 'Too many failed attempts. Account locked for 20 minutes.')
                return redirect('forgot_password')
            
            profile.save(update_fields=['otp_attempts'])
            attempts_left = 4 - profile.otp_attempts
            messages.error(request, f'Invalid OTP. {attempts_left} attempts remaining.')
            return render(request, 'verify_otp.html', {'email': email})

        # Success: mark verified and clear code
        profile.otp_code = ''
        profile.otp_created = None
        profile.otp_attempts = 0
        profile.otp_locked_until = None
        profile.save(update_fields=['otp_code', 'otp_created', 'otp_attempts', 'otp_locked_until'])
        request.session['otp_verified'] = True
        messages.success(request, 'OTP verified! Please set your new password.')
        return render(request, 'newpassword.html', {'email': email, 'success': 'OTP verified! Please set your new password.'})

    # GET: show form
    return render(request, 'verify_otp.html', {'email': email})
from django.shortcuts import render, HttpResponse, redirect
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.models import User
from django.utils import timezone
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.template.loader import render_to_string
import random
from datetime import timedelta, date
from django.urls import reverse
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
import json

from .models import (
    Complain, Complain_Response, Order, Order_Details, Profile, Product, Image, 
    Cart, Wishlist, Rating_And_Feedback, Return_Order, Return_Order_Details,
    Product_Category, Product_Sub_Category, Product_Brand, Product_Feature, 
    Product_Feature_Details, Offer, Product_Has_Offer, Payment,
    Purchase, Purchase_Details, Purchase_Return, Purchase_Return_Details,
    Supplier, Area, City, Company
)
from django.db.models import Avg, Count

import re
import logging

logger = logging.getLogger(__name__)


def normalize_phone(phone_str):
    """Remove non-digit characters from phone number."""
    if not phone_str:
        return ''
    return ''.join(filter(str.isdigit, phone_str))

from django.http import JsonResponse
from .models import Wishlist

# Create your views here.
@ensure_csrf_cookie
def index(request):
    # Public landing page (index) - render for all users
    return render(request, "index.html")

def wishlist_count_api(request):
    """Return the current wishlist count for the logged-in or anonymous user as JSON."""
    if request.user.is_authenticated:
        count = Wishlist.objects.filter(User=request.user).count()
    else:
        session_wishlist = request.session.get('wishlist', [])
        if isinstance(session_wishlist, list):
            count = len(session_wishlist)
        else:
            count = 0
    return JsonResponse({'wishlist_count': count})

@ensure_csrf_cookie
def login(request):
    # If already authenticated, check session type
    if request.user.is_authenticated:
        # If admin session, show message but allow them to see login page to switch
        if request.session.get('is_admin_session'):
            messages.warning(request, 'You are currently logged in as admin. Logout first to login as a client.')
            # Don't redirect - show login page so they can logout and login as client
        elif request.session.get('is_client_session'):
            # Already logged in as client, go to index
            return redirect('index')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user)
            
            # Mark this as a client session (not admin)
            request.session['is_admin_session'] = False
            request.session['is_client_session'] = True
            
            # After login send the user to the index (now the default landing)
            return redirect('index')
        else:
            # Re-render with a simple inline error for this standalone page
            return render(request, "login.html", {"error": "Invalid username or password."})

    return render(request, "login.html")


@ensure_csrf_cookie
def register(request):
    if request.user.is_authenticated:
        return redirect('index')

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        phone = normalize_phone(request.POST.get('phone', ''))
        gender = request.POST.get('gender', '')
        state = request.POST.get('state', '').strip()
        city = request.POST.get('city', '').strip()
        address = request.POST.get('address', '').strip()
        pincode = request.POST.get('pincode', '').strip()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')

        # Validation
        if not name:
            messages.error(request, 'Full name is required.')
            return render(request, "register.html")
            
        if not username:
            messages.error(request, 'Username is required.')
            return render(request, "register.html")
            
        if not email:
            messages.error(request, 'Email is required.')
            return render(request, "register.html")
            
        if not password:
            messages.error(request, 'Password is required.')
            return render(request, "register.html")

        if len(password) < 6:
            messages.error(request, 'Password must be at least 6 characters long.')
            return render(request, "register.html")

        if password != password2:
            messages.error(request, 'Passwords do not match.')
            return render(request, "register.html")

        # Validate email format
        if '@' not in email or '.' not in email.split('@')[-1]:
            messages.error(request, 'Please enter a valid email address.')
            return render(request, "register.html")

        # Check if username already exists
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken. Please choose another.')
            return render(request, "register.html")

        # Check if email already exists
        if User.objects.filter(email=email).exists():
            messages.error(request, 'An account with this email already exists.')
            return render(request, "register.html")

        # Validate phone number if provided
        if phone and not phone.isdigit():
            messages.error(request, 'Please enter a valid phone number.')
            return render(request, "register.html")

        try:
            # Create user with provided username and email
            user = User.objects.create_user(
                username=username, 
                email=email, 
                password=password, 
                first_name=name
            )
            user.save()

            # Create profile with extra details
            Profile.objects.create(
                user=user,
                phone=phone,
                gender=gender,
                state=state,
                city=city,
                address=address,
                pincode=pincode,
            )
            
            messages.success(request, 'Account created successfully! You can now log in.')
            return redirect('login')
            
        except Exception as e:
            # If profile creation fails, delete the user to maintain consistency
            if user:
                user.delete()
            logger.error(f'Registration error: {str(e)}')
            messages.error(request, 'An error occurred during registration. Please try again.')
            return render(request, "register.html")

    return render(request, "register.html")


def logout_view(request):
    auth_logout(request)
    messages.info(request, 'Logged out successfully.')
    return render(request, 'index.html', {'info': 'Logged out successfully.'})

@ensure_csrf_cookie
def admin_login(request):
    """Admin login view - separate from regular user login"""
    # If already authenticated as admin, redirect to dashboard
    if request.user.is_authenticated and request.user.is_staff:
        # Check if there's a 'next' parameter for redirection
        next_url = request.GET.get('next', 'admin_dashboard')
        if next_url.startswith('/admin/') and next_url != '/admin/login/':
            return redirect(next_url)
        return redirect('admin_dashboard')
    
    # If authenticated but not staff, show error
    if request.user.is_authenticated and not request.user.is_staff:
        messages.warning(request, 'You do not have admin privileges.')
        return redirect('index')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        remember = request.POST.get('remember')
        
        if not username or not password:
            messages.error(request, 'Please enter both username and password.')
            return render(request, "admin_login.html")
        
        # Authenticate user
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            # Check if user has admin/staff privileges
            if user.is_staff or user.is_superuser:
                auth_login(request, user)
                
                # Mark this as an admin-only session
                request.session['is_admin_session'] = True
                request.session['is_client_session'] = False
                
                # Handle remember me functionality
                if remember:
                    request.session.set_expiry(1209600)  # 2 weeks
                else:
                    request.session.set_expiry(0)  # Browser close
                
                messages.success(request, f'Welcome back, {user.username}!')
                
                # Redirect to next URL if provided (for Django admin), otherwise dashboard
                next_url = request.GET.get('next', '') or request.POST.get('next', '')
                if next_url and next_url.startswith('/admin/') and next_url != '/admin/login/':
                    return redirect(next_url)
                return redirect('admin_dashboard')  # Redirect to admin dashboard
            else:
                messages.error(request, 'Access denied. Admin privileges required.')
                return render(request, "admin_login.html")
        else:
            # Invalid credentials
            messages.error(request, 'Invalid username or password.')
            return render(request, "admin_login.html")

    return render(request, "admin_login.html")

def admin_dashboard(request):
    """Admin dashboard view - shows real dynamic data"""
    # Check if user is authenticated and is staff
    if not request.user.is_authenticated or not request.user.is_staff:
        messages.warning(request, 'You must be logged in as admin to access this page.')
        return redirect('admin_login')
    
    from django.db.models import Sum, Count
    from datetime import timedelta
    
    # Get date range from parameters
    start_date = request.GET.get('start')
    end_date = request.GET.get('end')
    
    # Parse dates or use defaults
    if start_date and end_date:
        try:
            from datetime import datetime
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            start_date = None
            end_date = None
    
    # If no valid dates, use current month
    if not start_date or not end_date:
        today = timezone.now().date()
        start_date = today.replace(day=1)
        end_date = today
    
    # Get user info
    user_name = request.user.first_name or request.user.username
    user_initial = request.user.first_name[0].upper() if request.user.first_name else request.user.username[0].upper()
    
    # Get current counts (filtered by date range)
    total_products = Order_Details.objects.filter(
        Order__Order_Date__gte=start_date,
        Order__Order_Date__lte=end_date
    ).values('Product').distinct().count()
    
    total_users = User.objects.filter(
        date_joined__date__gte=start_date,
        date_joined__date__lte=end_date
    ).count()
    
    total_orders = Order.objects.filter(
        Order_Date__gte=start_date,
        Order_Date__lte=end_date
    ).count()
    
    # Calculate total revenue from orders in date range
    total_revenue = Order.objects.filter(
        Order_Date__gte=start_date,
        Order_Date__lte=end_date
    ).aggregate(Sum('Order_Amount'))['Order_Amount__sum'] or 0
    
    # Get previous period counts for percentage calculations
    today = timezone.now().date()
    date_diff = (end_date - start_date).days
    prev_start_date = start_date - timedelta(days=date_diff + 1)
    prev_end_date = start_date - timedelta(days=1)
    
    # Products change
    products_prev_period = Order_Details.objects.filter(
        Order__Order_Date__gte=prev_start_date,
        Order__Order_Date__lte=prev_end_date
    ).values('Product').distinct().count()
    products_change = round(((total_products - products_prev_period) / (products_prev_period or 1)) * 100, 2)
    
    # Users change
    users_prev_period = User.objects.filter(
        date_joined__date__gte=prev_start_date,
        date_joined__date__lte=prev_end_date
    ).count()
    users_change = round(((total_users - users_prev_period) / (users_prev_period or 1)) * 100, 2)
    
    # Orders change
    orders_prev_period = Order.objects.filter(
        Order_Date__gte=prev_start_date,
        Order_Date__lte=prev_end_date
    ).count()
    orders_change = round(((total_orders - orders_prev_period) / (orders_prev_period or 1)) * 100, 2)
    
    # Revenue change
    revenue_prev_period = Order.objects.filter(
        Order_Date__gte=prev_start_date,
        Order_Date__lte=prev_end_date
    ).aggregate(Sum('Order_Amount'))['Order_Amount__sum'] or 0
    revenue_change = round(((total_revenue - revenue_prev_period) / (revenue_prev_period or 1)) * 100, 2)
    
    # Format numbers
    def format_number(num):
        if num >= 1000000:
            return f"{num/1000000:.2f}M"
        elif num >= 1000:
            return f"{num/1000:.2f}K"
        return f"{num:,}"
    
    def format_currency(num):
        if num >= 1000000:
            return f"${num/1000000:.2f}M"
        elif num >= 1000:
            return f"${num/1000:.2f}K"
        return f"${num:,}"
    
    # Get weekly sales data (within date range, split into 7 segments)
    weekly_sales = []
    weekly_labels = []
    days_in_range = (end_date - start_date).days + 1
    days_per_segment = max(1, days_in_range // 7)
    
    for i in range(7):
        segment_start = start_date + timedelta(days=i * days_per_segment)
        segment_end = min(segment_start + timedelta(days=days_per_segment), end_date + timedelta(days=1))
        
        daily_sales = Order.objects.filter(
            Order_Date__gte=segment_start,
            Order_Date__lt=segment_end
        ).aggregate(Sum('Order_Amount'))['Order_Amount__sum'] or 0
        weekly_sales.append(int(daily_sales))
        weekly_labels.append(segment_start.strftime('%b %d'))
    
    # Get monthly sales data (split date range into months)
    monthly_sales = []
    monthly_labels = []
    monthly_profit = []
    monthly_revenue = []
    
    current_date = start_date
    while current_date <= end_date:
        next_month_start = (current_date.replace(day=1) + timedelta(days=32)).replace(day=1)
        month_end = min(next_month_start - timedelta(days=1), end_date)
        
        month_sales = Order.objects.filter(
            Order_Date__gte=current_date,
            Order_Date__lte=month_end
        ).aggregate(Sum('Order_Amount'))['Order_Amount__sum'] or 0
        
        month_profit = month_sales * 0.2  # Assuming 20% profit margin
        
        monthly_sales.append(int(month_sales))
        monthly_revenue.append(int(month_sales))
        monthly_profit.append(int(month_profit))
        monthly_labels.append(current_date.strftime('%b'))
        
        current_date = next_month_start
        if len(monthly_labels) >= 12:  # Limit to 12 months max
            break
    
    # Get page views by source (simulated from wishlist and cart data)
    total_wishlist = Wishlist.objects.count()
    total_cart = Cart.objects.count()
    total_ratings = Rating_And_Feedback.objects.count()
    
    page_views_data = {
        'organic': int(total_ratings * 0.35),
        'direct': int(total_ratings * 0.20),
        'referral': int(total_ratings * 0.18),
        'social': int(total_ratings * 0.15),
        'email': int(total_ratings * 0.08),
        'paid': int(total_ratings * 0.04)
    }
    
    total_page_views = sum(page_views_data.values())
    
    # Get top browsers (simulated data based on user count)
    browsers = {
        'Chrome': int(total_users * 0.40),
        'Edge': int(total_users * 0.25),
        'Firefox': int(total_users * 0.20),
        'Safari': int(total_users * 0.15)
    }
    
    stats = {
        'total_products': format_number(total_products),
        'total_users': format_number(total_users),
        'total_revenue': format_currency(total_revenue),
        'total_sales': format_number(total_orders),
        'products_change': max(-99.99, min(99.99, products_change)),
        'users_change': max(-99.99, min(99.99, users_change)),
        'revenue_change': max(-99.99, min(99.99, revenue_change)),
        'sales_change': max(-99.99, min(99.99, orders_change)),
        'user_name': user_name,
        'user_initial': user_initial,
        'weekly_sales': weekly_sales,
        'weekly_labels': weekly_labels,
        'monthly_sales': monthly_sales,
        'monthly_profit': monthly_profit,
        'monthly_revenue': monthly_revenue,
        'monthly_labels': monthly_labels,
        'page_views_total': format_number(total_page_views),
        'page_views_increase': '22.5',
        'page_views_data': page_views_data,
        'browsers': browsers,
    }
    
    # Check if it's an AJAX request for data refresh
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        from django.http import JsonResponse
        return JsonResponse({
            'kpis': {
                'total_products': format_number(total_products),
                'total_users': format_number(total_users),
                'total_revenue': format_currency(total_revenue),
                'total_sales': format_number(total_orders),
                'products_change': max(-99.99, min(99.99, products_change)),
                'users_change': max(-99.99, min(99.99, users_change)),
                'revenue_change': max(-99.99, min(99.99, revenue_change)),
                'sales_change': max(-99.99, min(99.99, orders_change)),
            },
            'monthly_data': {
                'labels': monthly_labels,
                'profit': monthly_profit,
                'sales': monthly_sales,
                'revenue': monthly_revenue,
            },
            'weekly_data': {
                'labels': weekly_labels,
                'sales': weekly_sales,
            },
            'page_views': {
                'total': format_number(total_page_views),
                'increase': '22.5',
                'data': page_views_data,
            },
            'browsers': browsers,
        })
    
    # Fetch all database records for the sections
    # (Models already imported at top of file)
    
    # Fetch all data
    all_data = {
        # Orders
        'orders': Order.objects.select_related('User').all(),
        'order_details': Order_Details.objects.select_related('Order', 'Product').all(),
        'returns': Return_Order.objects.select_related('Order').all(),
        'return_details': Return_Order_Details.objects.select_related('Return_Order', 'Product').all(),
        
        # Customers (including admin users)
        'customers': Profile.objects.select_related('user').filter(user__is_staff=False).all(),
        'users': User.objects.all(),
        # Fetch users without profiles (admin users)
        'admin_users': User.objects.filter(is_staff=True),
        
        # Payments & Carts
        'payments': Payment.objects.select_related('Order', 'Purchase').all(),
        'carts': Cart.objects.select_related('User', 'Product').all(),
        
        # Products
        'products': Product.objects.select_related('Brand_id', 'Sub_id').all(),
        'product_images': Image.objects.select_related('Product').order_by('Product__Product_id', 'Image_id'),
        'categories': Product_Category.objects.all(),
        'sub_categories': Product_Sub_Category.objects.select_related('Category').all(),
        'brands': Product_Brand.objects.all(),
        'features': Product_Feature.objects.all(),
        'feature_details': Product_Feature_Details.objects.select_related('Product', 'Feature').all(),
        'offers': Offer.objects.prefetch_related('product_has_offer_set').all(),
        'product_offers': Product_Has_Offer.objects.select_related('Product', 'Offer').all(),
        
        # Feedback
        'ratings': Rating_And_Feedback.objects.select_related('User', 'Product').all(),
        'complaints': Complain.objects.all(),
        'complaint_responses': Complain_Response.objects.select_related('Complain').all(),
        'wishlists': Wishlist.objects.select_related('User', 'Product').all(),
        
        # Inventory
        'suppliers': Supplier.objects.select_related('Area_Pincode').all(),
        'areas': Area.objects.select_related('City').order_by('Area_Pincode'),
        'cities': City.objects.order_by('City_id'),
        
        # Purchases
        'purchases': Purchase.objects.select_related('Supplier').all(),
        'purchase_details': Purchase_Details.objects.select_related('Purchase', 'Product').all(),
        'purchase_returns': Purchase_Return.objects.select_related('Purchase').all(),
        'purchase_return_details': Purchase_Return_Details.objects.select_related('Purchase_Return', 'Product').all(),
        
        # Company
        'companies': Company.objects.select_related('Area_Pincode').all(),
    }
    
    # Merge with stats
    stats.update(all_data)
    
    # Add today's date for offer status checking
    stats['today'] = timezone.now().date()
    
    return render(request, "admin_dashboard.html", stats)

def admin_settings(request):
    """Admin settings view - for admin account management"""
    # Check if user is authenticated and is staff
    if not request.user.is_authenticated or not request.user.is_staff:
        messages.warning(request, 'You must be logged in as admin to access this page.')
        return redirect('admin_login')
    
    user = request.user
    try:
        profile = Profile.objects.get(user=user)
    except Profile.DoesNotExist:
        profile = Profile.objects.create(user=user)
    
    if request.method == 'POST':
        # Update user information
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        
        # Update password if provided
        current_password = request.POST.get('current_password', '').strip()
        new_password = request.POST.get('new_password', '').strip()
        confirm_password = request.POST.get('confirm_password', '').strip()
        
        # Update basic info
        if first_name:
            user.first_name = first_name
        if last_name:
            user.last_name = last_name
        if email:
            user.email = email
        
        # Update profile phone
        if phone:
            profile.phone = phone
            profile.save()
        
        # Handle password change
        if current_password and new_password:
            if user.check_password(current_password):
                if new_password == confirm_password:
                    if len(new_password) >= 8:
                        user.set_password(new_password)
                        user.save()
                        # Re-authenticate user after password change
                        auth_login(request, user)
                        messages.success(request, 'Password updated successfully!')
                    else:
                        messages.error(request, 'Password must be at least 8 characters long.')
                else:
                    messages.error(request, 'New passwords do not match.')
            else:
                messages.error(request, 'Current password is incorrect.')
        
        user.save()
        messages.success(request, 'Settings updated successfully!')
        return redirect('admin_settings')
    
    context = {
        'user': user,
        'profile': profile,
        'user_name': user.first_name or user.username,
        'user_initial': (user.first_name[0].upper() if user.first_name else user.username[0].upper()),
    }
    
    return render(request, "admin_settings.html", context)

def product(request):
    return render(request, "product.html", )

def product_detail(request, product_id):
    """Display full details for a single product.
    Resolves brand, category/subcategory, images, feature attributes, and reviews.
    """
    try:
        product = Product.objects.select_related('Brand_id', 'Sub_id', 'Sub_id__Category').get(Product_id=product_id)
    except Product.DoesNotExist:
        messages.error(request, 'Product not found.')
        return redirect('index')

    # Handle rating & feedback submission
    if request.method == 'POST':
        rating = request.POST.get('rating')
        feedback = (request.POST.get('feedback') or '').strip()
        if not request.user.is_authenticated:
            # For AJAX requests
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': 'Please login to submit a review.'}, status=401)
            messages.error(request, 'Please login to submit a review.')
            return redirect('login')
        try:
            rating_int = int(rating)
        except Exception:
            rating_int = None
        if not rating_int or rating_int < 1 or rating_int > 5:
            # For AJAX requests
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': 'Please select a rating between 1 and 5.'}, status=400)
            messages.error(request, 'Please select a rating between 1 and 5.')
            return redirect('product_detail', product_id=product_id)

        rf, created = Rating_And_Feedback.objects.get_or_create(
            User=request.user,
            Product=product,
            defaults={
                'Rating': rating_int,
                'Feedback_Date': timezone.now().date(),
                'Feedback_Details': feedback[:100],
            }
        )
        if not created:
            rf.Rating = rating_int
            rf.Feedback_Details = feedback[:100]
            rf.Feedback_Date = timezone.now().date()
            rf.save()

        # For AJAX requests, return JSON with updated rating data
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            # Recalculate ratings
            ratings_qs = Rating_And_Feedback.objects.filter(Product=product)
            agg = ratings_qs.aggregate(avg=Avg('Rating'), count=Count('id'))
            avg_rating = round(agg.get('avg') or 0, 1)
            rating_count = agg.get('count') or 0
            avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''
            
            return JsonResponse({
                'success': True,
                'avg_rating': avg_rating,
                'avg_stars': avg_stars,
                'rating_count': rating_count,
                'product_id': product_id
            })

        messages.success(request, 'Your review has been saved.')
        return redirect('product_detail', product_id=product_id)

    # Images for the product
    images_qs = Image.objects.filter(Product=product)
    image_urls = [img.Image.url for img in images_qs if img.Image]

    # Feature details (use first if multiple)
    feature_detail = None
    feature = None
    try:
        feature_detail = product.product_feature_details_set.select_related('Feature').first()
        feature = feature_detail.Feature if feature_detail else None
    except Exception:
        feature = None

    # Ratings and feedback
    ratings_qs = Rating_And_Feedback.objects.select_related('User').filter(Product=product)
    agg = ratings_qs.aggregate(avg=Avg('Rating'), count=Count('id'))
    avg_rating = round(agg.get('avg') or 0, 1)
    rating_count = agg.get('count') or 0

    feedback_items = []
    for rf in ratings_qs.order_by('-Feedback_Date', '-id')[:20]:
        try:
            stars = ('★' * int(rf.Rating)) + ('☆' * max(0, 5 - int(rf.Rating)))
        except Exception:
            stars = ''
        feedback_items.append({
            'user': rf.User.username,
            'date': rf.Feedback_Date,
            'rating': rf.Rating,
            'stars': stars,
            'text': rf.Feedback_Details or '',
        })

    avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''

    # Existing review by current user (if any)
    user_review = None
    if request.user.is_authenticated:
        user_review = Rating_And_Feedback.objects.filter(User=request.user, Product=product).first()

    context = {
        'product': product,
        'brand_name': product.Brand_id.Brand_Name if product.Brand_id else '',
        'category_name': product.Sub_id.Category.Category_Name if (product.Sub_id and product.Sub_id.Category) else '',
        'subcategory_name': product.Sub_id.Sub_Name if product.Sub_id else '',
        'image_urls': image_urls,
        'feature': feature,
        'avg_rating': avg_rating,
        'avg_stars': avg_stars,
        'rating_count': rating_count,
        'feedback_items': feedback_items,
        'user_review': user_review,
    }

    return render(request, "product.html", context)

@csrf_exempt
def get_product_rating(request, product_id):
    """API endpoint to get current rating for a product"""
    try:
        product = Product.objects.get(Product_id=product_id)
        ratings_qs = Rating_And_Feedback.objects.filter(Product=product)
        agg = ratings_qs.aggregate(avg=Avg('Rating'), count=Count('id'))
        avg_rating = round(agg.get('avg') or 0, 1)
        rating_count = agg.get('count') or 0
        avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''
        
        return JsonResponse({
            'success': True,
            'avg_rating': avg_rating,
            'avg_stars': avg_stars,
            'rating_count': rating_count,
            'product_id': product_id
        })
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def eyeglasses(request):
    return render(request, "eyeglasses.html")

def eyeglassesmen(request):
    return render(request, "eyeglassesmen.html")

def eyeglasseswomen(request):
    return render(request, "eyeglasseswomen.html")

def eyeglasseskid(request):
    return render(request, "eyeglasseskid.html")

def contactlens(request):
    return render(request, "contactlens.html")

def sunglasses(request):
    # Debug: Print all categories and product IDs for diagnosis
    all_products = Product.objects.select_related('Sub_id__Category').all()
    all_categories = set()
    all_ids = []
    for p in all_products:
        try:
            cat = p.Sub_id.Category.Category_Name if p.Sub_id and p.Sub_id.Category else None
        except Exception:
            cat = None
        all_categories.add(cat)
        all_ids.append((p.Product_id, cat))
    print(f"[DEBUG] All categories in DB: {sorted(list(all_categories))}")
    print(f"[DEBUG] All product IDs and categories: {all_ids}")
    # Render sunglasses with products from DB, including image, brand, and ratings
    try:
        product_id = request.GET.get('product_id')
        products = []
        debug_ids = []
        if product_id:
            products_qs = Product.objects.select_related('Brand_id', 'Sub_id', 'Sub_id__Category').filter(
                Product_id=product_id,
                Sub_id__Category__Category_Name__icontains='Sun Glass'
            )
        else:
            products_qs = Product.objects.select_related('Brand_id', 'Sub_id', 'Sub_id__Category').filter(
                Sub_id__Category__Category_Name__icontains='Sun Glass'
            ).order_by('Product_id')

        for pr in products_qs:
            img = Image.objects.filter(Product=pr).first()
            rating_agg = Rating_And_Feedback.objects.filter(Product=pr).aggregate(avg=Avg('Rating'), count=Count('id'))
            avg_rating = round(rating_agg.get('avg') or 0, 1)
            rating_count = rating_agg.get('count') or 0
            avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''

            products.append({
                'id': pr.Product_id,
                'brand': pr.Brand_id.Brand_Name if pr.Brand_id else '',
                'title': pr.Product_Description or '',
                'price': pr.Product_Price or 0,
                'image_url': img.Image.url if img and img.Image else '',
                'avg_rating': avg_rating,
                'avg_stars': avg_stars,
                'rating_count': rating_count,
            })
            debug_ids.append(pr.Product_id)
        print(f"[DEBUG] Sunglasses products count: {len(products)} | IDs: {debug_ids}")
    except Exception as e:
        print(f"[DEBUG] Sunglasses view error: {e}")
        products = []

    wishlist_ids = set()
    if request.user.is_authenticated:
        wishlist_ids = set(Wishlist.objects.filter(User=request.user).values_list('Product__Product_id', flat=True))
    else:
        session_wishlist = request.session.get('wishlist', [])
        wishlist_ids = set(int(pid) for pid in session_wishlist if str(pid).isdigit())

    return render(request, "sunglasses.html", { 'products': products, 'wishlist_ids': wishlist_ids })

def sunglassesmen(request):
    # Render sunglasses for men with products from DB
    try:
        products_qs = Product.objects.select_related('Brand_id', 'Sub_id', 'Sub_id__Category').filter(
            Sub_id__Sub_Name__iexact='Men',
            Sub_id__Category__Category_Name__icontains='Sun Glass'
        ).order_by('Product_id')

        products = []
        for pr in products_qs:
            img = Image.objects.filter(Product=pr).first()
            rating_agg = Rating_And_Feedback.objects.filter(Product=pr).aggregate(avg=Avg('Rating'), count=Count('id'))
            avg_rating = round(rating_agg.get('avg') or 0, 1)
            rating_count = rating_agg.get('count') or 0
            avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''
            products.append({
                'id': pr.Product_id,
                'brand': pr.Brand_id.Brand_Name if pr.Brand_id else '',
                'title': pr.Product_Description or '',
                'price': pr.Product_Price or 0,
                'image_url': img.Image.url if img and img.Image else '',
                'avg_rating': avg_rating,
                'avg_stars': avg_stars,
                'rating_count': rating_count,
            })
    except Exception:
        products = []

    wishlist_ids = set()
    if request.user.is_authenticated:
        wishlist_ids = set(Wishlist.objects.filter(User=request.user).values_list('Product__Product_id', flat=True))
    else:
        session_wishlist = request.session.get('wishlist', [])
        wishlist_ids = set(int(pid) for pid in session_wishlist if str(pid).isdigit())

    return render(request, "sunglassesmen.html", { 'products': products, 'wishlist_ids': wishlist_ids })

def sunglasseswomen(request):
    # Render sunglasses for women with products from DB
    try:
        products_qs = Product.objects.select_related('Brand_id', 'Sub_id', 'Sub_id__Category').filter(
            Sub_id__Sub_Name__iexact='Women',
            Sub_id__Category__Category_Name__icontains='Sun Glass'
        ).order_by('Product_id')

        products = []
        for pr in products_qs:
            img = Image.objects.filter(Product=pr).first()
            rating_agg = Rating_And_Feedback.objects.filter(Product=pr).aggregate(avg=Avg('Rating'), count=Count('id'))
            avg_rating = round(rating_agg.get('avg') or 0, 1)
            rating_count = rating_agg.get('count') or 0
            avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''
            products.append({
                'id': pr.Product_id,
                'brand': pr.Brand_id.Brand_Name if pr.Brand_id else '',
                'title': pr.Product_Description or '',
                'price': pr.Product_Price or 0,
                'image_url': img.Image.url if img and img.Image else '',
                'avg_rating': avg_rating,
                'avg_stars': avg_stars,
                'rating_count': rating_count,
            })
    except Exception:
        products = []

    wishlist_ids = set()
    if request.user.is_authenticated:
        wishlist_ids = set(Wishlist.objects.filter(User=request.user).values_list('Product__Product_id', flat=True))
    else:
        session_wishlist = request.session.get('wishlist', [])
        wishlist_ids = set(int(pid) for pid in session_wishlist if str(pid).isdigit())

    return render(request, "sunglasseswomen.html", { 'products': products, 'wishlist_ids': wishlist_ids })

def computerglasses(request):
    # Render computer glasses with products from DB, including image, brand, and ratings
    try:
        products_qs = Product.objects.select_related('Brand_id', 'Sub_id', 'Sub_id__Category').filter(
            Sub_id__Sub_Name__in=['Men', 'Women', 'Unisex'],
            Sub_id__Category__Category_Name__iexact='Computer Glasses'
        ).order_by('Product_id')[:24]
        
        products = []
        for pr in products_qs:
            img = Image.objects.filter(Product=pr).first()
            # Get average rating for the product
            rating_agg = Rating_And_Feedback.objects.filter(Product=pr).aggregate(avg=Avg('Rating'), count=Count('id'))
            avg_rating = round(rating_agg.get('avg') or 0, 1)
            rating_count = rating_agg.get('count') or 0
            avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''
            
            products.append({
                'id': pr.Product_id,
                'brand': pr.Brand_id.Brand_Name if pr.Brand_id else '',
                'title': pr.Product_Description or '',
                'price': pr.Product_Price or 0,
                'image_url': img.Image.url if img and img.Image else '',
                'avg_rating': avg_rating,
                'avg_stars': avg_stars,
                'rating_count': rating_count,
            })
    except Exception:
        products = []

    wishlist_ids = set()
    if request.user.is_authenticated:
        wishlist_ids = set(Wishlist.objects.filter(User=request.user).values_list('Product__Product_id', flat=True))
    else:
        session_wishlist = request.session.get('wishlist', [])
        wishlist_ids = set(int(pid) for pid in session_wishlist if str(pid).isdigit())

    return render(request, "computerglasses.html", { 'products': products, 'wishlist_ids': wishlist_ids })

@csrf_exempt
def filter_computerglasses(request):
    """AJAX endpoint for filtering computer glasses"""
    if request.method != 'GET':
        return JsonResponse({'error': 'Invalid request'}, status=400)
    
    try:
        products_qs = Product.objects.select_related('Brand_id', 'Sub_id', 'Sub_id__Category').filter(
            Sub_id__Sub_Name__in=['Men', 'Women', 'Unisex'],
            Sub_id__Category__Category_Name__iexact='Computer Glasses'
        ).order_by('Product_id')[:24]
        
        # Apply filters if requested - use getlist() to handle multiple values
        price_filters = request.GET.getlist('price', [])
        material_filters = request.GET.getlist('material', [])
        size_filters = request.GET.getlist('size', [])
        color_filters = request.GET.getlist('color', [])
        shape_filters = request.GET.getlist('shape', [])
        
        products = []
        for pr in products_qs:
            # Apply price filtering - show if matches ANY selected price
            if price_filters:
                price_match = False
                for price_filter in price_filters:
                    if price_filter == 'under_1000' and pr.Product_Price < 1000:
                        price_match = True
                        break
                    elif price_filter == '1000_1500' and (pr.Product_Price >= 1000 and pr.Product_Price <= 1500):
                        price_match = True
                        break
                    elif price_filter == '1500_2000' and (pr.Product_Price >= 1500 and pr.Product_Price <= 2000):
                        price_match = True
                        break
                    elif price_filter == 'above_2000' and pr.Product_Price > 2000:
                        price_match = True
                        break
                if not price_match:
                    continue
            
            # Apply material filtering - show if matches ANY selected material
            if material_filters:
                material_match = False
                try:
                    feature_detail = pr.product_feature_details_set.first()
                    if feature_detail and feature_detail.Feature:
                        product_material = (feature_detail.Feature.Frame_Material or '').lower()
                        for material_filter in material_filters:
                            if material_filter.lower() == product_material:
                                material_match = True
                                break
                except:
                    pass
                if not material_match:
                    continue
            
            # Apply size filtering - show if matches ANY selected size
            if size_filters:
                size_match = False
                try:
                    feature_detail = pr.product_feature_details_set.first()
                    if feature_detail and feature_detail.Feature:
                        product_size = (feature_detail.Feature.Frame_Size or '').lower()
                        for size_filter in size_filters:
                            if size_filter.lower() == product_size:
                                size_match = True
                                break
                except:
                    pass
                if not size_match:
                    continue
            
            # Apply color filtering - show if matches ANY selected color
            if color_filters:
                color_match = False
                try:
                    feature_detail = pr.product_feature_details_set.first()
                    if feature_detail and feature_detail.Feature:
                        product_color = (feature_detail.Feature.Frame_Color or '').lower()
                        for color_filter in color_filters:
                            if color_filter.lower() == product_color:
                                color_match = True
                                break
                except:
                    pass
                if not color_match:
                    continue
            
            # Apply shape filtering - show if matches ANY selected shape
            if shape_filters:
                shape_match = False
                try:
                    feature_detail = pr.product_feature_details_set.first()
                    if feature_detail and feature_detail.Feature:
                        product_shape = (feature_detail.Feature.Frame_Shape or '').lower()
                        for shape_filter in shape_filters:
                            if shape_filter.lower() == product_shape:
                                shape_match = True
                                break
                except:
                    pass
                if not shape_match:
                    continue
            
            img = Image.objects.filter(Product=pr).first()
            # Get average rating for the product
            rating_agg = Rating_And_Feedback.objects.filter(Product=pr).aggregate(avg=Avg('Rating'), count=Count('id'))
            avg_rating = round(rating_agg.get('avg') or 0, 1)
            rating_count = rating_agg.get('count') or 0
            avg_stars = ('★' * int(round(avg_rating))) + ('☆' * max(0, 5 - int(round(avg_rating)))) if rating_count else ''
            
            products.append({
                'id': pr.Product_id,
                'brand': pr.Brand_id.Brand_Name if pr.Brand_id else '',
                'title': pr.Product_Description or '',
                'price': pr.Product_Price or 0,
                'image_url': img.Image.url if img and img.Image else '',
                'avg_rating': avg_rating,
                'avg_stars': avg_stars,
                'rating_count': rating_count,
            })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    wishlist_ids = set()
    if request.user.is_authenticated:
        wishlist_ids = set(Wishlist.objects.filter(User=request.user).values_list('Product__Product_id', flat=True))
    else:
        session_wishlist = request.session.get('wishlist', [])
        wishlist_ids = set(int(pid) for pid in session_wishlist if str(pid).isdigit())

    return JsonResponse({
        'products': products,
        'wishlist_ids': list(wishlist_ids)
    })

    return render(request, "computerglasses.html", { 'products': products, 'wishlist_ids': wishlist_ids })



def about(request):
    # Public about page — available without login
    return render(request, "about.html")


def contact(request):
    # Public contact page — available without login
    from .models import Company
    data=request.POST
    # Query to get company details
    try:
        company = Company.objects.all().first()
    except Company.DoesNotExist:
        company = None
    
    
    return render(request, "contact.html", {'company': company})
def wishlist(request):
    # Prevent admin-only sessions from accessing client wishlist
    if request.user.is_authenticated and not is_valid_client_session(request):
        messages.warning(request, 'Please logout from admin panel and login with your client account to access your wishlist.')
        return redirect('login')
    
    data = []
    if request.user.is_authenticated:
        items = Wishlist.objects.select_related('Product', 'Product__Brand_id').filter(User=request.user)
        for w in items:
            img_obj = Image.objects.filter(Product=w.Product).first()
            data.append({
                'id': w.id,
                'product_id': w.Product.Product_id if w.Product else None,
                'brand': w.Product.Brand_id.Brand_Name if w.Product and w.Product.Brand_id else '',
                'title': w.Product.Product_Description if w.Product else '',
                'price': w.Product.Product_Price if w.Product else 0,
                'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
            })
    else:
        session_wishlist = request.session.get('wishlist', [])
        products = {p.Product_id: p for p in Product.objects.select_related('Brand_id').filter(Product_id__in=session_wishlist)}
        for pid in session_wishlist:
            product = products.get(int(pid)) if str(pid).isdigit() else None
            if not product:
                continue
            img_obj = Image.objects.filter(Product=product).first()
            data.append({
                'id': None,
                'product_id': product.Product_id,
                'brand': product.Brand_id.Brand_Name if product.Brand_id else '',
                'title': product.Product_Description or '',
                'price': product.Product_Price or 0,
                'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
            })

    return render(request, "wishlist.html", {'items': data})

def add_to_cart(request):
    """Add product to cart. Guests use session cart; logged-in users use DB cart."""
    if request.method != 'POST':
        return redirect('computerglasses')

    product_id = request.POST.get('product_id')
    quantity_raw = request.POST.get('quantity', '1')
    try:
        quantity = int(quantity_raw)
        if quantity < 1:
            quantity = 1
    except Exception:
        quantity = 1

    try:
        product = Product.objects.get(Product_id=product_id)
    except Product.DoesNotExist:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'message': 'Product not found.'})
        messages.error(request, 'Product not found.')
        return redirect('computerglasses')

    price_value = product.Product_Price or 0
    stock = product.Quantity_In_Stock or 0

    if request.user.is_authenticated:
        # Persisted cart for logged-in users
        from django.db import transaction
        with transaction.atomic():
            cart_line, created = Cart.objects.get_or_create(
                User=request.user,
                Product=product,
                defaults={
                    'Quantity': quantity,
                    'Price': price_value,
                }
            )

            if not created:
                current_qty = cart_line.Quantity or 0
                desired_qty = current_qty + quantity
                if stock and desired_qty > stock:
                    msg = f"Product out of stock. Available: {stock}."
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({'success': False, 'message': msg, 'available': stock})
                    messages.error(request, msg)
                    return redirect(request.META.get('HTTP_REFERER') or 'computerglasses')

                cart_line.Quantity = desired_qty
                cart_line.Price = price_value
                cart_line.save()
                # Force commit to DB so cart_count_api sees the update immediately
                transaction.on_commit(lambda: None)
    else:
        # Session-based cart for guests: dict {product_id: quantity}
        session_cart = request.session.get('cart', {})
        if not isinstance(session_cart, dict):
            session_cart = {}
        current_qty = int(session_cart.get(str(product_id), 0))
        desired_qty = current_qty + quantity
        if stock and desired_qty > stock:
            msg = f"Product out of stock. Available: {stock}."
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'message': msg, 'available': stock})
            messages.error(request, msg)
            return redirect(request.META.get('HTTP_REFERER') or 'computerglasses')
        session_cart[str(product_id)] = desired_qty
        request.session['cart'] = session_cart
        request.session.modified = True

    # Remove from wishlist if present
    if request.user.is_authenticated:
        from .models import Wishlist
        Wishlist.objects.filter(User=request.user, Product=product).delete()
    else:
        session_wishlist = request.session.get('wishlist', [])
        session_wishlist = [pid for pid in session_wishlist if str(pid) != str(product_id)]
        request.session['wishlist'] = session_wishlist
        request.session.modified = True

    # Check if AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'message': 'Added to cart.'})
    
    return redirect('cart')


def add_to_wishlist(request):
    """Add product to wishlist. Auth users store in DB; guests in session."""
    if request.method != 'POST':
        return redirect('computerglasses')

    product_id = request.POST.get('product_id')
    if not product_id:
        return redirect('computerglasses')

    try:
        product = Product.objects.get(Product_id=product_id)
    except Product.DoesNotExist:
        messages.error(request, 'Product not found.')
        return redirect('computerglasses')

    if request.user.is_authenticated:
        Wishlist.objects.get_or_create(
            User=request.user, 
            Product=product,
            defaults={'Wdate': date.today()}
        )
    else:
        session_wishlist = request.session.get('wishlist', [])
        if str(product_id) not in [str(pid) for pid in session_wishlist]:
            session_wishlist.append(product_id)
            request.session['wishlist'] = session_wishlist
            request.session.modified = True

    # Check if AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'message': 'Added to wishlist.'})
    
    return redirect(request.POST.get('next') or request.META.get('HTTP_REFERER') or 'computerglasses')


def remove_from_wishlist(request):
    if request.method != 'POST':
        return redirect('wishlist')

    wid = request.POST.get('wishlist_id')
    product_id = request.POST.get('product_id')

    if request.user.is_authenticated:
        qs = Wishlist.objects.filter(User=request.user)
        if wid:
            qs = qs.filter(id=wid)
        elif product_id:
            qs = qs.filter(Product__Product_id=product_id)
        qs.delete()
    else:
        session_wishlist = request.session.get('wishlist', [])
        session_wishlist = [pid for pid in session_wishlist if str(pid) != str(product_id) and str(pid) != str(wid)]
        request.session['wishlist'] = session_wishlist
        request.session.modified = True

    # Check if AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'message': 'Removed from wishlist.'})
    
    return redirect(request.POST.get('next') or request.META.get('HTTP_REFERER') or 'wishlist')


def cart(request):
    """Show cart for both guests (session) and logged-in users (DB)."""
    # Prevent admin-only sessions from accessing client cart
    if request.user.is_authenticated and not is_valid_client_session(request):
        messages.warning(request, 'Please logout from admin panel and login with your client account to access the cart.')
        return redirect('login')
    
    items_data = []
    total = 0

    if request.user.is_authenticated:
        cart_items = Cart.objects.select_related('Product', 'Product__Brand_id').filter(User=request.user)
        for item in cart_items:
            img_obj = Image.objects.filter(Product=item.Product).first()
            line_total = (item.Price or 0) * (item.Quantity or 0)
            total += line_total
            items_data.append({
                'brand': item.Product.Brand_id.Brand_Name if item.Product and item.Product.Brand_id else '',
                'title': '',
                'price': item.Price or 0,
                'quantity': item.Quantity or 0,
                'line_total': line_total,
                'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
                'product_id': item.Product.Product_id if item.Product else None,
            })
    else:
        session_cart = request.session.get('cart', [])
        # If session_cart is a dict (new format), convert to list of dicts for display
        if isinstance(session_cart, dict):
            session_cart_list = [
                {'product_id': int(pid), 'quantity': qty}
                for pid, qty in session_cart.items()
            ]
        else:
            session_cart_list = session_cart

        product_ids = [c.get('product_id') for c in session_cart_list]
        products = {p.Product_id: p for p in Product.objects.select_related('Brand_id').filter(Product_id__in=product_ids)}
        for entry in session_cart_list:
            pid = entry.get('product_id')
            qty = entry.get('quantity', 0) or 0
            product = products.get(int(pid)) if pid is not None else None
            if not product:
                continue
            img_obj = Image.objects.filter(Product=product).first()
            price_value = product.Product_Price or 0
            line_total = price_value * qty
            total += line_total
            items_data.append({
                'brand': product.Brand_id.Brand_Name if product.Brand_id else '',
                'title': '',
                'price': price_value,
                'quantity': qty,
                'line_total': line_total,
                'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
                'product_id': product.Product_id,
            })

    return render(request, "cart.html", {'items': items_data, 'total': total})


def remove_from_cart(request):
    if request.method != 'POST':
        return redirect('cart')
    product_id = request.POST.get('product_id')
    if not product_id:
        return redirect('cart')

    if request.user.is_authenticated:
        Cart.objects.filter(User=request.user, Product__Product_id=product_id).delete()
    else:
        session_cart = request.session.get('cart', [])
        session_cart = [c for c in session_cart if str(c) != str(product_id)]
        request.session['cart'] = session_cart
        request.session.modified = True

    # Check if AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        # Return updated cart data
        items_data = []
        total = 0
        
        if request.user.is_authenticated:
            cart_items = Cart.objects.select_related('Product', 'Product__Brand_id').filter(User=request.user)
            for item in cart_items:
                img_obj = Image.objects.filter(Product=item.Product).first()
                line_total = (item.Price or 0) * (item.Quantity or 0)
                total += line_total
                items_data.append({
                    'brand': item.Product.Brand_id.Brand_Name if item.Product and item.Product.Brand_id else '',
                    'title': '',
                    'price': item.Price or 0,
                    'quantity': item.Quantity or 0,
                    'line_total': line_total,
                    'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
                    'product_id': item.Product.Product_id if item.Product else None,
                })
        else:
            session_cart = request.session.get('cart', [])
            items_data = []
            total = 0
            if session_cart and isinstance(session_cart[0], dict):
                # List of dicts
                product_ids = [c.get('product_id') for c in session_cart]
                products = {p.Product_id: p for p in Product.objects.select_related('Brand_id').filter(Product_id__in=product_ids)}
                for entry in session_cart:
                    pid = entry.get('product_id')
                    qty = entry.get('quantity', 0) or 0
                    product = products.get(int(pid)) if pid is not None else None
                    if not product:
                        continue
                    img_obj = Image.objects.filter(Product=product).first()
                    price_value = product.Product_Price or 0
                    line_total = price_value * qty
                    total += line_total
                    items_data.append({
                        'brand': product.Brand_id.Brand_Name if product.Brand_id else '',
                        'title': '',
                        'price': price_value,
                        'quantity': qty,
                        'line_total': line_total,
                        'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
                        'product_id': product.Product_id,
                    })
            else:
                # List of product IDs
                product_ids = session_cart
                products = {p.Product_id: p for p in Product.objects.select_related('Brand_id').filter(Product_id__in=product_ids)}
                for pid in session_cart:
                    product = products.get(int(pid)) if pid is not None else None
                    if not product:
                        continue
                    img_obj = Image.objects.filter(Product=product).first()
                    price_value = product.Product_Price or 0
                    line_total = price_value
                    total += line_total
                    items_data.append({
                        'brand': product.Brand_id.Brand_Name if product.Brand_id else '',
                        'title': '',
                        'price': price_value,
                        'quantity': 1,
                        'line_total': line_total,
                        'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
                        'product_id': product.Product_id,
                    })
        
        return JsonResponse({
            'success': True,
            'message': 'Removed from cart.',
            'items': items_data,
            'total': total
        })
    
    return redirect('cart')


def update_cart_quantity(request):
    """Increment or decrement cart quantity; min 1, capped by stock."""
    if request.method != 'POST':
        return redirect('cart')

    product_id = request.POST.get('product_id')
    action = request.POST.get('action')
    if not product_id or action not in ('inc', 'dec'):
        return redirect('cart')

    delta = 1 if action == 'inc' else -1

    if request.user.is_authenticated:
        try:
            cart_line = Cart.objects.select_related('Product').get(User=request.user, Product__Product_id=product_id)
        except Cart.DoesNotExist:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'message': 'Item not found in cart.'})
            messages.error(request, 'Item not found in cart.')
            return redirect('cart')

        stock = (cart_line.Product.Quantity_In_Stock if cart_line.Product else 0) or 0
        new_qty = (cart_line.Quantity or 1) + delta
        if new_qty < 1:
            new_qty = 1
        if delta > 0 and stock and new_qty > stock:
            msg = f"Product out of stock. Available: {stock}."
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'message': msg})
            messages.error(request, msg)
            return redirect('cart')
        cart_line.Quantity = new_qty
        if cart_line.Product:
            cart_line.Price = cart_line.Product.Product_Price or cart_line.Price or 0
        cart_line.save()
    else:
        session_cart = request.session.get('cart', [])
        for item in session_cart:
            if str(item.get('product_id')) == str(product_id):
                qty = item.get('quantity', 1) or 1
                # Get stock for the product
                try:
                    product = Product.objects.get(Product_id=product_id)
                    stock = product.Quantity_In_Stock or 0
                except Product.DoesNotExist:
                    stock = 0
                qty += delta
                if qty < 1:
                    qty = 1
                if delta > 0 and stock and qty > stock:
                    msg = f"Product out of stock. Available: {stock}."
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({'success': False, 'message': msg})
                    messages.error(request, msg)
                    return redirect('cart')
                item['quantity'] = qty
                break
        request.session['cart'] = session_cart
        request.session.modified = True

    # Check if AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        # Return updated cart data
        items_data = []
        total = 0
        
        if request.user.is_authenticated:
            cart_items = Cart.objects.select_related('Product', 'Product__Brand_id').filter(User=request.user)
            for item in cart_items:
                img_obj = Image.objects.filter(Product=item.Product).first()
                line_total = (item.Price or 0) * (item.Quantity or 0)
                total += line_total
                items_data.append({
                    'brand': item.Product.Brand_id.Brand_Name if item.Product and item.Product.Brand_id else '',
                    'title': '',
                    'price': item.Price or 0,
                    'quantity': item.Quantity or 0,
                    'line_total': line_total,
                    'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
                    'product_id': item.Product.Product_id if item.Product else None,
                })
        else:
            session_cart = request.session.get('cart', [])
            product_ids = [c.get('product_id') for c in session_cart]
            products = {p.Product_id: p for p in Product.objects.select_related('Brand_id').filter(Product_id__in=product_ids)}
            for entry in session_cart:
                pid = entry.get('product_id')
                qty = entry.get('quantity', 0) or 0
                product = products.get(int(pid)) if pid is not None else None
                if not product:
                    continue
                img_obj = Image.objects.filter(Product=product).first()
                price_value = product.Product_Price or 0
                line_total = price_value * qty
                total += line_total
                items_data.append({
                    'brand': product.Brand_id.Brand_Name if product.Brand_id else '',
                    'title': '',
                    'price': price_value,
                    'quantity': qty,
                    'line_total': line_total,
                    'image_url': img_obj.Image.url if img_obj and img_obj.Image else '',
                    'product_id': product.Product_id,
                })
        
        return JsonResponse({
            'success': True,
            'message': 'Quantity updated.',
            'items': items_data,
            'total': total
        })
    
    return redirect('cart')

def inquiry(request):
    # Simple inquiry page using the same fields as the contact form
    if request.method == "POST":
        data = request.POST
        name = data.get('User_Name')
        email = data.get('User_Email')
        subject = data.get('Complain_Subject')
        details = data.get('Complain_Detail')

        Complain.objects.create(
            User_Name=name,
            User_Email=email,
            Complain_Subject=subject,
            Complain_Description=details,
            Complain_Date=timezone.now().date(),
        )
        messages.success(request, 'Your inquiry has been submitted. We will reach out soon.')
        # messages.success(request, 'Your inquiry has been submitted. We will reach out soon.')

    return render(request, "inqury.html")

def inquiry_status(request):
    """Lookup inquiry status by name and email and show the latest response."""
    status = None
    response_text = None
    complain = None
    complaints = []
    rows = []  # (complain, latest_response)

    if request.method == "POST":
        name = request.POST.get('User_Name', '').strip()
        email = request.POST.get('User_Email', '').strip()

        if not name or not email:
            messages.error(request, 'Name and email are required to check status.')
        else:
            complaints = list(Complain.objects.filter(User_Name=name, User_Email=email).order_by('-Complain_Date', '-Complain_id'))
            if complaints:
                for c in complaints:
                    latest_response = Complain_Response.objects.filter(Complain=c).order_by('-Response_id').first()
                    rows.append((c, latest_response))
                # keep compatibility with single status display
                first_resp = rows[0][1]
                status = first_resp.Complain_Status if first_resp else 'Pending'
                response_text = first_resp.Response_Description if first_resp else None
                complain = rows[0][0]
            else:
                messages.error(request, 'No inquiry found for the provided name and email.')

    context = {
        'complain': complain,
        'status': status,
        'response_text': response_text,
        'rows': rows,
    }
    return render(request, "response.html", context)



def account(request):
    # Show account / profile to authenticated users
    if not request.user.is_authenticated:
        messages.info(request, 'Please login to access your profile.')
        return redirect('login')
    
    # Prevent admin-only sessions from accessing client account
    if not is_valid_client_session(request):
        messages.warning(request, 'Please logout from admin panel and login with your client account.')
        return redirect('login')

    # Get or create profile for the user
    profile, created = Profile.objects.get_or_create(user=request.user)

    context = {
        'user': request.user,
        'profile': profile,
    }
    return render(request, 'account.html', context)


def account_edit(request):
    # Allow authenticated users to edit their profile and change password
    if not request.user.is_authenticated:
        messages.info(request, 'Please login to edit your profile.')
        return redirect('login')
    
    # Prevent admin-only sessions from accessing client account
    if not is_valid_client_session(request):
        messages.warning(request, 'Please logout from admin panel and login with your client account.')
        return redirect('login')

    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)

    if request.method == 'POST':
        # Profile fields
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = normalize_phone(request.POST.get('phone', ''))
        gender = request.POST.get('gender', '').strip()
        state = request.POST.get('state', '').strip()
        city = request.POST.get('city', '').strip()
        address = request.POST.get('address', '').strip()
        pincode = request.POST.get('pincode', '').strip()

        if name:
            user.first_name = name
        
        if email:
            # Check if email already exists for another user
            if User.objects.filter(email=email).exclude(id=user.id).exists():
                messages.error(request, 'This email is already in use.')
                return redirect('account_edit')
            user.email = email
        
        user.save()

        profile.phone = phone
        profile.gender = gender
        profile.state = state
        profile.city = city
        profile.address = address
        profile.pincode = pincode
        profile.save()

        # Password change (optional)
        current_pw = request.POST.get('current_password')
        new_pw = request.POST.get('new_password')
        new_pw2 = request.POST.get('new_password2')

        if current_pw or new_pw or new_pw2:
            # All fields must be provided
            if not (current_pw and new_pw and new_pw2):
                messages.error(request, 'To change password, fill all password fields.')
                return redirect('account_edit')

            if new_pw != new_pw2:
                messages.error(request, 'New passwords do not match.')
                return redirect('account_edit')

            # Verify current password
            auth_user = authenticate(request, username=user.username, password=current_pw)
            if auth_user is None:
                messages.error(request, 'Current password is incorrect.')
                return redirect('account_edit')

            # Set new password and re-login
            user.set_password(new_pw)
            user.save()
            auth_login(request, user)
            messages.success(request, 'Password changed successfully.')

        messages.success(request, 'Profile updated successfully.')
        return redirect('account')

    context = {'user': user, 'profile': profile}
    return render(request, 'account_edit.html', context)


def forgot_password(request):
    """Send password reset OTP to user's registered email.
    User enters their email address to initiate the password reset process.
    """
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip()
        if not email:
            messages.error(request, 'Please enter your email address.')
            return redirect('forgot_password')

        try:
            user = User.objects.get(email=email)
            profile = Profile.objects.get(user=user)
        except User.DoesNotExist:
            messages.error(request, 'No account found for that email address.')
            return redirect('forgot_password')
        except Profile.DoesNotExist:
            messages.error(request, 'Profile not found. Please contact support.')
            return redirect('forgot_password')

        # Check if user is locked out
        if profile.otp_locked_until and timezone.now() < profile.otp_locked_until:
            remaining = profile.otp_locked_until - timezone.now()
            minutes = int(remaining.total_seconds() // 60) + 1
            messages.error(request, f'Account locked due to too many failed attempts. Please try again in {minutes} minute(s).')
            return redirect('forgot_password')

        # Generate and store OTP on the profile; keep a debug copy in session for local dev
        otp_code, sent = _send_otp_for_profile(profile, request)

        # Store email in session for the verification step
        request.session['otp_email'] = email
        request.session['otp_verified'] = False
        request.session.set_expiry(600)  # 10 minutes

        if sent:
            messages.success(request, f'OTP sent to your email ({user.email}). Check your inbox.')
        else:
            messages.warning(request, 'Email not configured. Please contact support.')

        return render(request, 'verify_otp.html', {'email': email})

    # GET: render simple form
    return render(request, 'forgot_password.html')


def _send_otp_for_profile(profile, request):
    """Generate and send an OTP for the given Profile.
    Stores otp_code and otp_created on the profile.
    Returns the otp string and a boolean sent_via_email.
    """
    otp = f"{random.randint(100000, 999999)}"
    profile.otp_code = otp
    profile.otp_created = timezone.now()
    profile.otp_attempts = 0
    profile.otp_locked_until = None
    profile.save()

    sent_via_email = False
    
    # Try to send OTP via Email
    try:
        from django.core.mail import send_mail
        
        # Get email from user object (not profile)
        email = profile.user.email
        subject = 'Your Vision Password Reset OTP'
        
        # Create email body with OTP
        message_body = f'''Hello,

Your Vision password reset OTP is: {otp}

This code is valid for 10 minutes. Please do not share this code with anyone.

If you did not request a password reset, please ignore this email.

Best regards,
Vision Team'''
        
        # Try to send email
        if email:
            try:
                send_mail(
                    subject=subject,
                    message=message_body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[email],
                    fail_silently=False,
                )
                logger.info(f'OTP email sent successfully to {email}')
                sent_via_email = True
            except Exception as email_error:
                logger.error(f'Failed to send OTP email: {email_error}', exc_info=True)
        else:
            logger.warning('Email address not found for user')
    except Exception as e:
        logger.error(f'Failed to send OTP: {e}', exc_info=True)

    return otp, sent_via_email




def newpassword(request):
    # Only allow if OTP was verified
    if not request.session.get('otp_verified'):
        messages.error(request, 'OTP verification required. Please start again.')
        return redirect('forgot_password')

    email = request.session.get('otp_email')
    if not email:
        messages.error(request, 'Session expired. Please start again.')
        return redirect('forgot_password')

    try:
        user = User.objects.get(email=email)
        profile = Profile.objects.get(user=user)
    except (User.DoesNotExist, Profile.DoesNotExist):
        messages.error(request, 'Invalid session. Please start again.')
        return redirect('forgot_password')

    if request.method == 'POST':
        new_password = request.POST.get('new_password')
       
        if not new_password:
            messages.error(request, 'Please enter a new password.')
            return redirect('newpassword')
        user.set_password(new_password)
        user.save()
        # Clear session flags
        for k in ['otp_verified', 'otp_email']:
            try:
                del request.session[k]
            except KeyError:
                pass
        messages.success(request, 'Password reset successful. You may now log in.')
        return redirect('login')

    return render(request, "newpassword.html")

def verify_email(request, uidb64, token):
    """Validate the email token link and allow the user to reset password.
    Sets `password_reset_user` in session on success and redirects to `reset_password`.
    """
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except Exception:
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        request.session['password_reset_user'] = user.id
        request.session.set_expiry(600)
        messages.success(request, 'Email verified. You may now reset your password.')
        return redirect('reset_password')
    else:
        messages.error(request, 'Verification link invalid or expired.')
        return redirect('forgot_password')


@ensure_csrf_cookie
def reset_password(request):
    # Step 3: set new password (only allowed if verified via OTP)
    # Only allow if OTP was verified
    if not request.session.get('otp_verified'):
        messages.error(request, 'OTP verification required. Please start again.')
        return redirect('forgot_password')

    email = request.session.get('otp_email')
    if not email:
        messages.error(request, 'Session expired. Please start again.')
        return redirect('forgot_password')

    try:
        user = User.objects.get(email=email)
        profile = Profile.objects.get(user=user)
    except (User.DoesNotExist, Profile.DoesNotExist):
        messages.error(request, 'Invalid session. Please start again.')
        return redirect('forgot_password')

    if request.method == 'POST':
        pw1 = request.POST.get('password')
       
        pw2 = request.POST.get('password2')
        if not (pw1 and pw2):
            messages.error(request, 'Both password fields are required.')
            return redirect('reset_password')
        if pw1 != pw2:
            messages.error(request, 'Passwords do not match.')
            return redirect('reset_password')

        user.set_password(pw1)
        user.save()
        # Clear session flags
        for k in ['otp_verified', 'otp_email']:
            try:
                del request.session[k]
            except KeyError:
                pass
        messages.success(request, 'Password reset successful. You may now log in.')
        return redirect('login')

    return render(request, 'reset_password.html')


def resend_otp(request):
    """Resend OTP to the user's email.
    Generates a new OTP (different from the previous one) and sends it.
    """
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip()
        if not email:
            messages.error(request, 'Email is required.')
            return redirect('forgot_password')

        try:
            user = User.objects.get(email=email)
            profile = Profile.objects.get(user=user)
        except (User.DoesNotExist, Profile.DoesNotExist):
            messages.error(request, 'Invalid email address.')
            return redirect('forgot_password')

        # Check if user is locked out
        if profile.otp_locked_until and timezone.now() < profile.otp_locked_until:
            remaining = profile.otp_locked_until - timezone.now()
            minutes = int(remaining.total_seconds() // 60) + 1
            messages.error(request, f'Account locked due to too many failed attempts. Please try again in {minutes} minute(s).')
            return redirect('forgot_password')

        # Generate new OTP (different from previous)
        new_otp = f"{random.randint(100000, 999999)}"
        profile.otp_code = new_otp
        profile.otp_created = timezone.now()
        profile.otp_attempts = 0  # Reset attempts on resend
        profile.save()

        # Send new OTP via email
        try:
            from django.core.mail import send_mail
            subject = 'Your Vision Password Reset OTP (Resent)'
            message_body = f'''Hello,

Your new Vision password reset OTP is: {new_otp}

This code is valid for 10 minutes. Please do not share this code with anyone.

If you did not request a password reset, please ignore this email.

Best regards,
Vision Team'''
            
            send_mail(
                subject=subject,
                message=message_body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            logger.info(f'Resent OTP email to {email}')
            messages.success(request, f'New OTP sent to {email}. Check your inbox.')
        except Exception as email_error:
            logger.error(f'Failed to resend OTP email: {email_error}', exc_info=True)
            messages.warning(request, 'Could not resend OTP. Please try again.')

def checkout(request):
    """Checkout page - user provides shipping and payment information"""
    if request.method == 'GET':
        # Prevent admin-only sessions from accessing checkout
        if request.user.is_authenticated and not is_valid_client_session(request):
            messages.warning(request, 'Please logout from admin panel and login with your client account to checkout.')
            return redirect('login')
        
        # Get cart items
        if not request.user.is_authenticated:
            messages.warning(request, 'Please login to checkout.')
            return redirect('login')
        
        cart_items = Cart.objects.select_related('Product', 'Product__Brand_id').filter(User=request.user)
        if not cart_items.exists():
            messages.warning(request, 'Your cart is empty.')
            return redirect('cart')
        
        # Calculate totals
        items_data = []
        subtotal = 0
        for item in cart_items:
            line_total = (item.Price or 0) * (item.Quantity or 0)
            subtotal += line_total
            items_data.append({
                'title': item.Product.Product_Description if item.Product else '',
                'price': item.Price or 0,
                'quantity': item.Quantity or 0,
                'line_total': line_total,
                'product_id': item.Product.Product_id if item.Product else None,
            })
        
        # Calculate taxes and total
        gst_rate = 18  # 18% GST
        gst = int(subtotal * gst_rate / 100)
        shipping = 100  # Fixed shipping cost
        total = subtotal + gst + shipping
        
        # Get user profile for pre-filled data
        user_profile = Profile.objects.filter(user=request.user).first()
        
        context = {
            'items': items_data,
            'subtotal': subtotal,
            'gst_rate': gst_rate,
            'gst': gst,
            'shipping': shipping,
            'total': total,
            'user_profile': user_profile or {},
        }
        
        return render(request, 'checkout.html', context)
    
    elif request.method == 'POST':
        # Process checkout - create order
        if not request.user.is_authenticated:
            messages.error(request, 'Authentication required.')
            return redirect('login')
        
        # Get cart items
        cart_items = Cart.objects.select_related('Product').filter(User=request.user)
        if not cart_items.exists():
            messages.error(request, 'Cart is empty.')
            return redirect('cart')
        
        # Get form data
        phone = request.POST.get('phone', '').strip()
        address = request.POST.get('address', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        pincode = request.POST.get('pincode', '').strip()
        payment_method = request.POST.get('payment_method', 'cod')
        
        # Validate required fields
        if not all([phone, address, city, state, pincode]):
            messages.error(request, 'Please fill all shipping details.')
            return redirect('checkout')
        
        # Calculate totals
        subtotal = sum((item.Price or 0) * (item.Quantity or 0) for item in cart_items)
        gst = int(subtotal * 18 / 100)
        shipping = 100
        total = subtotal + gst + shipping
        
        try:
            # Validate stock availability before creating order
            stock_errors = []
            for item in cart_items:
                if item.Product:
                    available_stock = item.Product.Quantity_In_Stock or 0
                    if item.Quantity > available_stock:
                        product_desc = item.Product.Product_Description or f"Product #{item.Product.Product_id}"
                        stock_errors.append(
                            f"{product_desc}: Only {available_stock} units available (requested {item.Quantity})"
                        )
            
            if stock_errors:
                for error in stock_errors:
                    messages.error(request, error)
                messages.error(request, 'Please update your cart quantities.')
                return redirect('cart')
            
            # Create order
            from django.utils import timezone
            from datetime import datetime
            
            # Get next order ID
            last_order = Order.objects.all().order_by('-Order_id').first()
            new_order_id = (last_order.Order_id if last_order else 1000) + 1
            
            order = Order.objects.create(
                Order_id=new_order_id,
                Order_Date=timezone.now().date(),
                Order_Amount=total,
                Is_Cancel_Order=0,
                Order_Status='Pending',
                Order_Location=f"{address}, {city}, {state} - {pincode}",
                GST=gst,
                User=request.user
            )
            
            # Create order details for each cart item
            for item in cart_items:
                Order_Details.objects.create(
                    Order=order,
                    Product=item.Product,
                    Quantity=item.Quantity,
                    Price=item.Price
                )
            
            # Update user profile with shipping info
            profile, created = Profile.objects.get_or_create(user=request.user)
            profile.phone = phone
            profile.address = address
            profile.city = city
            profile.state = state
            profile.pincode = pincode
            profile.save()
            
            # Clear cart
            cart_items.delete()
            
            # Redirect to receipt page
            return redirect('order_receipt', order_id=order.Order_id)
            
        except Exception as e:
            logger.error(f'Checkout error: {str(e)}', exc_info=True)
            messages.error(request, f'Error processing order: {str(e)}')
            return redirect('checkout')

def order_receipt(request, order_id):
    """Display order receipt after successful purchase"""
    try:
        order = Order.objects.select_related('User').get(Order_id=order_id)
        
        # Verify the order belongs to the current user
        if order.User != request.user:
            messages.error(request, 'Unauthorized access.')
            return redirect('cart')
        
        # Get order details
        order_details = Order_Details.objects.select_related('Product').filter(Order=order)
        
        items_data = []
        for detail in order_details:
            line_total = (detail.Price or 0) * (detail.Quantity or 0)
            items_data.append({
                'brand': detail.Product.Brand_id.Brand_Name if detail.Product.Brand_id else '',
                'title': detail.Product.Product_Description or '',
                'price': detail.Price or 0,
                'quantity': detail.Quantity or 0,
                'line_total': line_total,
            })
        
        # Calculate totals
        subtotal = sum(item['line_total'] for item in items_data)
        
        context = {
            'order': order,
            'items': items_data,
            'subtotal': subtotal,
            'gst': order.GST,
            'shipping': 100,
            'total': order.Order_Amount,
            'order_date': order.Order_Date.strftime('%d %B %Y'),
        }
        
        return render(request, 'order_receipt.html', context)
    
    except Order.DoesNotExist:
        messages.error(request, 'Order not found.')
        return redirect('cart')
    except Exception as e:
        logger.error(f'Receipt error: {str(e)}', exc_info=True)
        messages.error(request, 'Error loading receipt.')
        return redirect('cart')

# ==================== API Endpoints for Admin Dashboard ====================

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import json
from django.utils import timezone
from datetime import datetime

@require_http_methods(["POST"])
def api_create_user(request):
    """API endpoint to create a new user account"""
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        if not data.get('username'):
            return JsonResponse({'success': False, 'message': 'Username is required'}, status=400)
        if not data.get('email'):
            return JsonResponse({'success': False, 'message': 'Email is required'}, status=400)
        if not data.get('password'):
            return JsonResponse({'success': False, 'message': 'Password is required'}, status=400)
        
        # Check if username already exists
        if User.objects.filter(username=data['username']).exists():
            return JsonResponse({'success': False, 'message': 'Username already exists'}, status=400)
        
        # Check if email already exists
        if User.objects.filter(email=data['email']).exists():
            return JsonResponse({'success': False, 'message': 'Email already exists'}, status=400)
        
        # Create user
        user = User.objects.create_user(
            username=data['username'],
            email=data['email'],
            password=data['password'],
            first_name=data.get('first_name', ''),
            last_name=data.get('last_name', '')
        )
        
        # Set staff status if provided
        if data.get('is_staff'):
            user.is_staff = True
            user.save()
        
        # Create or update profile
        profile, created = Profile.objects.get_or_create(user=user)
        profile.phone = data.get('phone', '')
        profile.save()
        
        return JsonResponse({
            'success': True,
            'message': 'User created successfully',
            'user_id': user.id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_product(request):
    """API endpoint to create a new product"""
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        if not data.get('price'):
            return JsonResponse({'success': False, 'message': 'Price is required'}, status=400)
        quantity = data.get('stock_quantity') or data.get('quantity_in_stock') or 0
        
        # Get the next product ID
        last_product = Product.objects.all().order_by('-Product_id').first()
        new_id = (last_product.Product_id + 1) if last_product else 1
        
        # Create product
        product = Product.objects.create(
            Product_id=new_id,
            Product_Price=int(float(data['price'])),
            Quantity_In_Stock=int(quantity) if str(quantity).isdigit() else 0,
            Product_Description=data.get('description', ''),
        )
        
        # Add brand if provided
        if data.get('brand_id'):
            try:
                product.Brand_id = Product_Brand.objects.get(Brand_id=int(data['brand_id']))
                product.save()
            except:
                pass
        
        # Add sub category if provided
        if data.get('sub_category_id'):
            try:
                product.Sub_id = Product_Sub_Category.objects.get(Sub_id=int(data['sub_category_id']))
                product.save()
            except:
                pass
        
        return JsonResponse({
            'success': True,
            'message': 'Product created successfully',
            'product_id': product.Product_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_offer(request):
    """API endpoint to create a new offer/discount"""
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        if not data.get('offer_name'):
            return JsonResponse({'success': False, 'message': 'Offer name is required'}, status=400)
        if not data.get('start_date'):
            return JsonResponse({'success': False, 'message': 'Start date is required'}, status=400)
        if not data.get('end_date'):
            return JsonResponse({'success': False, 'message': 'End date is required'}, status=400)
        
        # Get next offer ID
        last_offer = Offer.objects.all().order_by('-Offer_id').first()
        new_id = (last_offer.Offer_id + 1) if last_offer else 1
        
        # Parse dates
        start_date = datetime.strptime(data['start_date'].split('T')[0], '%Y-%m-%d').date()
        end_date = datetime.strptime(data['end_date'].split('T')[0], '%Y-%m-%d').date()
        
        # Create offer
        offer = Offer.objects.create(
            Offer_id=new_id,
            Offer_Name=data['offer_name'],
            Start_Date=start_date,
            End_Date=end_date
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Offer created successfully',
            'offer_id': offer.Offer_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_category(request):
    """API endpoint to create a new category"""
    try:
        data = json.loads(request.body)
        
        if not data.get('category_name'):
            return JsonResponse({'success': False, 'message': 'Category name is required'}, status=400)
        
        # Get next category ID
        last_category = Product_Category.objects.all().order_by('-Category_id').first()
        new_id = (last_category.Category_id + 1) if last_category else 1
        
        category = Product_Category.objects.create(
            Category_id=new_id,
            Category_Name=data['category_name']
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Category created successfully',
            'category_id': category.Category_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_subcategory(request):
    """API endpoint to create a new subcategory"""
    try:
        data = json.loads(request.body)
        
        if not data.get('sub_category_name'):
            return JsonResponse({'success': False, 'message': 'Sub-category name is required'}, status=400)
        
        if not data.get('category_id'):
            return JsonResponse({'success': False, 'message': 'Parent category is required'}, status=400)
        
        # Verify parent category exists
        try:
            parent_category = Product_Category.objects.get(Category_id=int(data['category_id']))
        except Product_Category.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Parent category not found'}, status=400)
        
        # Get next subcategory ID
        last_subcategory = Product_Sub_Category.objects.all().order_by('-Sub_id').first()
        new_id = (last_subcategory.Sub_id + 1) if last_subcategory else 1
        
        subcategory = Product_Sub_Category.objects.create(
            Sub_id=new_id,
            Sub_Name=data['sub_category_name'],
            Category=parent_category
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Sub-category created successfully',
            'sub_id': subcategory.Sub_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_brand(request):
    """API endpoint to create a new brand"""
    try:
        data = json.loads(request.body)
        
        if not data.get('company_name'):
            return JsonResponse({'success': False, 'message': 'Brand name is required'}, status=400)
        
        if not data.get('brand_id'):
            return JsonResponse({'success': False, 'message': 'Brand ID is required'}, status=400)
        
        brand_id = int(data.get('brand_id'))
        
        # Check if Brand ID already exists
        if Product_Brand.objects.filter(Brand_id=brand_id).exists():
            return JsonResponse({'success': False, 'message': f'Brand ID {brand_id} already exists'}, status=400)
        
        brand = Product_Brand.objects.create(
            Brand_id=brand_id,
            Brand_Name=data['company_name']
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Brand created successfully',
            'brand_id': brand.Brand_id
        })
    
    except ValueError:
        return JsonResponse({'success': False, 'message': 'Brand ID must be a valid number'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_supplier(request):
    """API endpoint to create a new supplier"""
    try:
        data = json.loads(request.body)
        
        if not data.get('supplier_name'):
            return JsonResponse({'success': False, 'message': 'Supplier name is required'}, status=400)
        if not data.get('email'):
            return JsonResponse({'success': False, 'message': 'Email is required'}, status=400)
        if not data.get('phone'):
            return JsonResponse({'success': False, 'message': 'Contact number is required'}, status=400)
        if not data.get('address'):
            return JsonResponse({'success': False, 'message': 'Address is required'}, status=400)
        if not data.get('area_pincode'):
            return JsonResponse({'success': False, 'message': 'Area is required'}, status=400)
        
        # Get next supplier ID
        last_supplier = Supplier.objects.all().order_by('-Supplier_id').first()
        new_id = (last_supplier.Supplier_id + 1) if last_supplier else 1
        
        # Get the area
        try:
            area = Area.objects.get(Area_Pincode=int(data['area_pincode']))
        except Area.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Selected area does not exist'}, status=400)
        
        supplier = Supplier.objects.create(
            Supplier_id=new_id,
            Supplier_Name=data['supplier_name'],
            Supplier_Email=data['email'],
            Supplier_MobileNo=int(data.get('phone', '0')) or 0,
            Supplier_Address=data.get('address', ''),
            Area_Pincode=area
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Supplier created successfully',
            'supplier_id': supplier.Supplier_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_city(request):
    """API endpoint to create a new city"""
    try:
        data = json.loads(request.body)
        
        if not data.get('city_name'):
            return JsonResponse({'success': False, 'message': 'City name is required'}, status=400)
        if not data.get('city_id'):
            return JsonResponse({'success': False, 'message': 'City ID is required'}, status=400)
        
        # Check if city ID already exists
        if City.objects.filter(City_id=int(data['city_id'])).exists():
            return JsonResponse({'success': False, 'message': 'City ID already exists'}, status=400)
        
        city = City.objects.create(
            City_id=int(data['city_id']),
            City_Name=data['city_name']
        )
        
        return JsonResponse({
            'success': True,
            'message': 'City created successfully',
            'city_id': city.City_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_area(request):
    """API endpoint to create a new area"""
    try:
        data = json.loads(request.body)
        
        if not data.get('area_name'):
            return JsonResponse({'success': False, 'message': 'Area name is required'}, status=400)
        if not data.get('pincode'):
            return JsonResponse({'success': False, 'message': 'Pincode is required'}, status=400)
        
        # Get next area pincode ID
        last_area = Area.objects.all().order_by('-Area_Pincode').first()
        new_id = (last_area.Area_Pincode + 1) if last_area else 1
        
        area = Area.objects.create(
            Area_Pincode=int(data['pincode']),
            Area_Name=data['area_name']
        )
        
        # Set city if provided
        if data.get('city_id'):
            try:
                area.City = City.objects.get(City_id=int(data['city_id']))
                area.save()
            except:
                pass
        
        return JsonResponse({
            'success': True,
            'message': 'Area created successfully',
            'area_pincode': area.Area_Pincode
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_feature(request):
    """API endpoint to create a new product feature"""
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        if not data.get('frame_material'):
            return JsonResponse({'success': False, 'message': 'Frame Material is required'}, status=400)
        
        # Get next feature ID
        last_feature = Product_Feature.objects.all().order_by('-Feature_id').first()
        new_id = (last_feature.Feature_id + 1) if last_feature else 1
        
        feature = Product_Feature.objects.create(
            Feature_id=new_id,
            Frame_Color=data['frame_color'],
            Frame_Shape=data['frame_shape'],
            Frame_Size=data['frame_size'],
            Frame_Material=data['frame_material'],
            Disposability=data.get('disposability', ''),
            Lens_Color=data.get('lens_color', ''),
            Lens_Technology=data.get('lens_technology', '')
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Feature created successfully',
            'feature_id': feature.Feature_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_feature_detail(request):
    """API endpoint to create a new product feature detail"""
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        if not data.get('product_id'):
            return JsonResponse({'success': False, 'message': 'Product is required'}, status=400)
        if not data.get('feature_id'):
            return JsonResponse({'success': False, 'message': 'Feature is required'}, status=400)
        
        # Get the product and feature
        try:
            product = Product.objects.get(Product_id=int(data['product_id']))
            feature = Product_Feature.objects.get(Feature_id=int(data['feature_id']))
        except Product.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Product not found'}, status=404)
        except Product_Feature.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Feature not found'}, status=404)
        
        # Create the feature detail
        feature_detail = Product_Feature_Details.objects.create(
            Product=product,
            Feature=feature
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Feature detail created successfully',
            'feature_detail_id': feature_detail.id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_company(request):
    """API endpoint to create or update company information"""
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        if not data.get('company_name'):
            return JsonResponse({'success': False, 'message': 'Company name is required'}, status=400)
        if not data.get('company_address'):
            return JsonResponse({'success': False, 'message': 'Company address is required'}, status=400)
        if not data.get('company_mobile'):
            return JsonResponse({'success': False, 'message': 'Company mobile is required'}, status=400)
        if not data.get('company_email'):
            return JsonResponse({'success': False, 'message': 'Company email is required'}, status=400)
        
        # Get the area if provided
        area = None
        if data.get('area_pincode'):
            try:
                area = Area.objects.get(Area_Pincode=int(data['area_pincode']))
            except Area.DoesNotExist:
                return JsonResponse({'success': False, 'message': 'Selected area does not exist'}, status=400)
        
        # Check if company already exists (usually there's only one)
        company = Company.objects.first()
        
        if company:
            # Update existing company
            company.Company_Name = data['company_name']
            company.Company_Address = data['company_address']
            company.Company_Mobile = data['company_mobile']
            company.Company_Email = data['company_email']
            if data.get('gst_no'):
                company.GST_No = data['gst_no']
            if area:
                company.Area_Pincode = area
            company.save()
            company_id = company.Company_id
        else:
            # Create new company
            new_id = 1
            company = Company.objects.create(
                Company_id=new_id,
                Company_Name=data['company_name'],
                Company_Address=data['company_address'],
                Company_Mobile=data['company_mobile'],
                Company_Email=data['company_email'],
                GST_No=data.get('gst_no', ''),
                Area_Pincode=area
            )
            company_id = company.Company_id
        
        return JsonResponse({
            'success': True,
            'message': 'Company information saved successfully',
            'company_id': company_id
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


# ==================== Admin Forgot Password API Endpoints ====================

@require_http_methods(["POST"])
def api_admin_send_otp(request):
    """Send OTP to admin's email for password reset"""
    try:
        data = json.loads(request.body)
        email = data.get('email', '').strip()
        
        if not email:
            return JsonResponse({'success': False, 'message': 'Email is required'}, status=400)
        
        # Find admin user
        try:
            user = User.objects.get(email=email, is_staff=True)
            profile = Profile.objects.get(user=user)
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'No admin account found for this email'}, status=400)
        except Profile.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Admin profile not found'}, status=400)
        
        # Check if locked out
        if profile.otp_locked_until and timezone.now() < profile.otp_locked_until:
            remaining = profile.otp_locked_until - timezone.now()
            minutes = int(remaining.total_seconds() // 60) + 1
            return JsonResponse({
                'success': False,
                'message': f'Account locked. Try again in {minutes} minute(s)'
            }, status=400)
        
        # Generate OTP
        otp = f"{random.randint(100000, 999999)}"
        profile.otp_code = otp
        profile.otp_created = timezone.now()
        profile.otp_attempts = 0
        profile.otp_locked_until = None
        profile.save()
        
        # Send OTP via email
        try:
            from django.core.mail import send_mail
            subject = 'Admin Portal - Password Reset OTP'
            message = f'''Hello Admin,

Your password reset OTP is: {otp}

This code is valid for 10 minutes. Please do not share this code with anyone.

If you did not request this, please ignore this email.

Best regards,
Vision Admin Team'''
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
        except Exception as e:
            logger.error(f'Failed to send admin OTP email: {e}')
            return JsonResponse({
                'success': False,
                'message': 'Failed to send OTP. Please contact support.'
            }, status=500)
        
        return JsonResponse({
            'success': True,
            'message': 'OTP sent to your email'
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_admin_verify_otp(request):
    """Verify OTP for admin password reset"""
    try:
        data = json.loads(request.body)
        email = data.get('email', '').strip()
        otp = data.get('otp', '').strip()
        
        if not email or not otp:
            return JsonResponse({'success': False, 'message': 'Email and OTP required'}, status=400)
        
        # Find admin user
        try:
            user = User.objects.get(email=email, is_staff=True)
            profile = Profile.objects.get(user=user)
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Admin account not found'}, status=400)
        except Profile.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Admin profile not found'}, status=400)
        
        # Check if locked out
        if profile.otp_locked_until and timezone.now() < profile.otp_locked_until:
            remaining = profile.otp_locked_until - timezone.now()
            minutes = int(remaining.total_seconds() // 60) + 1
            return JsonResponse({
                'success': False,
                'message': f'Account locked. Try again in {minutes} minute(s)'
            }, status=400)
        
        # Check OTP expiry (10 minutes)
        if not profile.otp_created or timezone.now() - profile.otp_created > timedelta(minutes=10):
            return JsonResponse({'success': False, 'message': 'OTP expired. Please request a new one'}, status=400)
        
        # Check attempt limit
        if profile.otp_attempts >= 4:
            profile.otp_locked_until = timezone.now() + timedelta(minutes=20)
            profile.save(update_fields=['otp_locked_until'])
            return JsonResponse({
                'success': False,
                'message': 'Too many failed attempts. Account locked for 20 minutes.'
            }, status=400)
        
        # Verify OTP
        if otp != (profile.otp_code or ''):
            profile.otp_attempts += 1
            if profile.otp_attempts >= 4:
                profile.otp_locked_until = timezone.now() + timedelta(minutes=20)
            profile.save(update_fields=['otp_attempts', 'otp_locked_until'])
            
            remaining_attempts = 4 - profile.otp_attempts
            if remaining_attempts > 0:
                return JsonResponse({
                    'success': False,
                    'message': f'Invalid OTP. {remaining_attempts} attempts remaining'
                }, status=400)
            else:
                return JsonResponse({
                    'success': False,
                    'message': 'Too many failed attempts. Account locked for 20 minutes.'
                }, status=400)
        
        # OTP verified successfully
        return JsonResponse({
            'success': True,
            'message': 'OTP verified successfully'
        })
    
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_admin_reset_password(request):
    """Reset admin password after OTP verification"""
    try:
        data = json.loads(request.body)
        email = data.get('email', '').strip()
        new_password = data.get('new_password', '').strip()
        
        if not email or not new_password:
            return JsonResponse({'success': False, 'message': 'Email and password required'}, status=400)
        
        if len(new_password) < 8:
            return JsonResponse({'success': False, 'message': 'Password must be at least 8 characters'}, status=400)
        
        # Find admin user
        try:
            user = User.objects.get(email=email, is_staff=True)
            profile = Profile.objects.get(user=user)
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Admin account not found'}, status=400)
        except Profile.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Admin profile not found'}, status=400)
        
        # Reset password
        user.set_password(new_password)
        user.save()
        
        # Clear OTP data
        profile.otp_code = None
        profile.otp_created = None
        profile.otp_attempts = 0
        profile.otp_locked_until = None
        profile.save(update_fields=['otp_code', 'otp_created', 'otp_attempts', 'otp_locked_until'])
        
        # Log the password reset
        logger.info(f'Admin password reset for user: {user.username}')
        
        return JsonResponse({
            'success': True,
            'message': 'Password reset successfully'
        })
    
    except Exception as e:
        logger.error(f'Admin password reset error: {e}')
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST", "DELETE"])
def api_delete_user(request):
    """API endpoint to delete a user and all related data"""
    try:
        data = json.loads(request.body)
        user_id = data.get('user_id')
        
        if not user_id:
            return JsonResponse({'success': False, 'message': 'User ID is required'}, status=400)
        
        # Get the user
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'User not found'}, status=404)
        
        # Prevent deleting superusers or current user
        if user.is_superuser:
            return JsonResponse({'success': False, 'message': 'Cannot delete superuser'}, status=403)
        
        if request.user.id == user_id:
            return JsonResponse({'success': False, 'message': 'Cannot delete yourself'}, status=403)
        
        username = user.username
        
        # Delete user - CASCADE will handle related records:
        # - Profile (OneToOneField with CASCADE)
        # - Cart items (ForeignKey with CASCADE)
        # - Wishlist items (ForeignKey with CASCADE)
        # - Orders (ForeignKey with CASCADE)
        #   - Order_Details (through Order CASCADE)
        #   - Payment (through Order CASCADE)
        #   - Return_Order (through Order CASCADE)
        # - Rating_And_Feedback (ForeignKey with CASCADE)
        user.delete()
        
        logger.info(f'User deleted: {username} (ID: {user_id})')
        
        return JsonResponse({
            'success': True,
            'message': f'User {username} and all related data deleted successfully'
        })
    
    except Exception as e:
        logger.error(f'Delete user error: {e}')
        return JsonResponse({'success': False, 'message': str(e)}, status=500)

def api_delete_record(request):
    """API endpoint to delete any record type"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method'}, status=405)
    
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'success': False, 'message': 'Unauthorized'}, status=403)
    
    try:
        data = json.loads(request.body)
        record_type = data.get('type')
        record_id = data.get('id')
        
        if not record_type or not record_id:
            return JsonResponse({'success': False, 'message': 'Type and ID are required'}, status=400)
        
        # Map record types to models
        model_map = {
            'rating': Rating_And_Feedback,
            'order': Order,
            'return': Return_Order,
            'return_order': Return_Order,
            'payment': Payment,
            'cart': Cart,
            'product': Product,
            'complaint': Complain,
            'wishlist': Wishlist,
            'category': Product_Category,
            'subcategory': Product_Sub_Category,
            'brand': Product_Brand,
            'feature': Product_Feature,
            'feature_detail': Product_Feature_Details,
            'area': Area,
            'city': City,
            'supplier': Supplier,
            'company': Company,
            'image': Image,
            'offer': Offer,
            'customer': User,
            'staff': User,
        }
        
        if record_type not in model_map:
            return JsonResponse({'success': False, 'message': 'Invalid record type'}, status=400)
        
        # Get the model
        model = model_map[record_type]
        
        # Get and delete the record
        try:
            record = model.objects.get(pk=record_id)
            record.delete()
            
            logger.info(f'{record_type.capitalize()} deleted: ID {record_id}')
            
            return JsonResponse({
                'success': True,
                'message': f'{record_type.capitalize()} deleted successfully'
            })
        except model.DoesNotExist:
            return JsonResponse({'success': False, 'message': f'{record_type.capitalize()} not found'}, status=404)
    
    except Exception as e:
        logger.error(f'Delete record error: {e}')
        return JsonResponse({'success': False, 'message': str(e)}, status=500)

@require_http_methods(["POST"])
def api_update_record(request):
    """API endpoint to update records from the admin dashboard edit modal."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'success': False, 'message': 'Unauthorized'}, status=403)

    try:
        # Handle both JSON and multipart form data
        if request.content_type and 'application/json' in request.content_type:
            data = json.loads(request.body or '{}')
        else:
            # For multipart form data, combine POST and FILES
            data = {}
            for key, val in request.POST.items():
                data[key] = val
        
        record_type = data.get('type')
        record_id = data.get('id')
        
        logger.info(f'Update request - Type: {record_type}, ID: {record_id}, Data keys: {list(data.keys())}, Files: {list(request.FILES.keys())}')
        
        if not record_type or record_id is None:
            return JsonResponse({'success': False, 'message': 'Type and ID are required'}, status=400)

        # Map record types to models
        model_map = {
            'order': Order,
            'return': Return_Order,
            'payment': Payment,
            'product': Product,
            'image': Image,
            'category': Product_Category,
            'subcategory': Product_Sub_Category,
            'brand': Product_Brand,
            'feature': Product_Feature,
            'feature_detail': Product_Feature_Details,
            'area': Area,
            'city': City,
            'supplier': Supplier,
            'company': Company,
            'offer': Offer,
        }
        model_cls = model_map.get(record_type)
        if not model_cls:
            return JsonResponse({'success': False, 'message': 'Unsupported record type'}, status=400)

        # Fetch object by primary key (pk maps to the custom primary key)
        try:
            obj = model_cls.objects.get(pk=record_id)
        except model_cls.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Record not found'}, status=404)

        # Field name mappings from UI keys to model fields
        field_mappings = {
            'order': {
                'status': 'Order_Status',
                'location': 'Order_Location',
                'amount': 'Order_Amount',
            },
            'return': {
                'reason': 'Return_Order_Description',
            },
            'payment': {
                'status': 'Payment_Status',
                'method': 'Payment_Mode',
            },
            'product': {
                'description': 'Product_Description',
                'price': 'Product_Price',
                'brand_id': 'Brand_id',
                'sub_id': 'Sub_id',
                'quantity_in_stock': 'Quantity_In_Stock',
                'stock_quantity': 'Quantity_In_Stock',
            },
            'image': {
                'product_id': 'Product',
            },
            'category': {
                'name': 'Category_Name',
            },
            'subcategory': {
                'name': 'Sub_Name',
                'category_id': 'Category',
            },
            'brand': {
                'name': 'Brand_Name',
            },
            'feature': {
                'frame_color': 'Frame_Color',
                'frame_shape': 'Frame_Shape',
                'frame_size': 'Frame_Size',
                'frame_material': 'Frame_Material',
                'disposability': 'Disposability',
                'lens_color': 'Lens_Color',
                'lens_technology': 'Lens_Technology',
            },
            'feature_detail': {
                'product_id': 'Product',
                'feature_id': 'Feature',
            },
            'area': {
                'name': 'Area_Name',
                'area_name': 'Area_Name',
                # Pincode is primary key, should not be updated
                'city_id': 'City',
            },
            'city': {
                'name': 'City_Name',
                'city_name': 'City_Name',
            },
            'supplier': {
                'supplier_name': 'Supplier_Name',
                'email': 'Supplier_Email',
                'phone': 'Supplier_MobileNo',
                'address': 'Supplier_Address',
                'area_pincode': 'Area_Pincode',
            },
            'company': {
                'company_name': 'Company_Name',
                'name': 'Company_Name',
                'company_mobile': 'Company_Mobile',
                'phone': 'Company_Mobile',
                'company_email': 'Company_Email',
                'email': 'Company_Email',
                'company_address': 'Company_Address',
                'address': 'Company_Address',
                'gst_no': 'GST_No',
                'gst': 'GST_No',
                'area_pincode': 'Area_Pincode',
                'area_id': 'Area_Pincode',
            },
            'offer': {
                'offer_name': 'Offer_Name',
                'start_date': 'Start_Date',
                'end_date': 'End_Date',
                'is_active': 'Is_Active',
            },
            'complaint': {
                'user_name': 'User_Name',
                'user_email': 'User_Email',
                'subject': 'Complain_Subject',
                'description': 'Complain_Description',
            },
        }
        mapping = field_mappings.get(record_type, {})

        # Build updates: only set attributes that exist on the model
        updates = {}
        
        # Track old values for order status to handle cancellations
        old_order_status = None
        old_is_cancel_order = None
        if record_type == 'order':
            old_order_status = obj.Order_Status
            old_is_cancel_order = obj.Is_Cancel_Order
        
        for key, val in data.items():
            if key in ('type', 'id', 'record_type', 'record_id', 'csrfmiddlewaretoken', 'category_id'):
                continue
            
            # Skip discount field for offers - it's handled separately below
            if record_type == 'offer' and key == 'discount':
                continue
            
            # Skip primary key fields that should not be updated
            if record_type == 'area' and key in ('pincode', 'Area_Pincode'):
                logger.info(f'Skipping primary key field: {key} for area update')
                continue
            
            if record_type == 'city' and key in ('city_id', 'City_id'):
                logger.info(f'Skipping primary key field: {key} for city update')
                continue
            
            # Skip empty values for product_id
            if key == 'product_id' and not val:
                continue
                
            model_field = mapping.get(key, key)
            if hasattr(obj, model_field):
                try:
                    field = obj._meta.get_field(model_field)
                    from django.db.models import IntegerField, ForeignKey
                    
                    # Handle ForeignKey fields
                    if isinstance(field, ForeignKey) and val not in (None, ''):
                        related_model = field.related_model
                        val = related_model.objects.get(pk=int(val))
                        setattr(obj, model_field, val)
                        updates[model_field] = str(val)
                    # Handle integer fields
                    elif isinstance(field, IntegerField) and val not in (None, ''):
                        val = int(val)
                        setattr(obj, model_field, val)
                        updates[model_field] = val
                    else:
                        setattr(obj, model_field, val)
                        updates[model_field] = val
                except Exception as e:
                    logger.warning(f'Field update error for {model_field}: {e}')
                    pass

        # Handle order cancellation - restore stock
        if record_type == 'order':
            new_status = obj.Order_Status
            new_is_cancel = obj.Is_Cancel_Order
            
            # Check if order is being cancelled
            if (new_status == 'Cancelled' or new_is_cancel == 1) and (old_order_status != 'Cancelled' and old_is_cancel_order != 1):
                # Order is being cancelled, restore stock
                order_details = Order_Details.objects.filter(Order=obj).select_related('Product')
                for detail in order_details:
                    if detail.Product:
                        from django.db.models import F
                        Product.objects.filter(
                            Product_id=detail.Product.Product_id
                        ).update(
                            Quantity_In_Stock=F('Quantity_In_Stock') + detail.Quantity
                        )
                        logger.info(
                            f"Stock restored for cancelled order {obj.Order_id}: "
                            f"Product {detail.Product.Product_id} + {detail.Quantity} units"
                        )
                updates['stock_restored'] = True

        # Handle offer discount update (stored in Product_Has_Offer)
        if record_type == 'offer' and 'discount' in data:
            discount_value = data.get('discount')
            if discount_value:
                # Update the discount in Product_Has_Offer
                # Product_Has_Offer and Product are already imported at module level
                product_offer = Product_Has_Offer.objects.filter(Offer=obj).first()
                if product_offer:
                    product_offer.Discount = float(discount_value)
                    product_offer.save()
                    updates['discount'] = discount_value
                    logger.info(f'Offer discount updated: {discount_value}%')
                else:
                    # Create a Product_Has_Offer record with a placeholder product (first product)
                    # Admin should later associate specific products with this offer
                    first_product = Product.objects.first()
                    if first_product:
                        product_offer = Product_Has_Offer.objects.create(
                            Offer=obj,
                            Product=first_product,
                            Discount=float(discount_value)
                        )
                        updates['discount'] = discount_value
                        updates['note'] = f'Created with placeholder product ID {first_product.Product_id}'
                        logger.info(f'Created Product_Has_Offer with discount {discount_value}% for placeholder product')
                    else:
                        logger.warning('No products available to create Product_Has_Offer record')

        # Handle image file upload for image records
        if record_type == 'image':
            if 'image_file' in request.FILES:
                image_file = request.FILES['image_file']
                if image_file:
                    obj.Image = image_file
                    updates['Image'] = image_file.name
                    logger.info(f'Image file uploaded: {image_file.name}')

        if not updates:
            logger.warning(f'No updates to apply for {record_type} ID {record_id}')
            return JsonResponse({'success': False, 'message': 'No valid fields to update'}, status=400)

        # Prepare fields for saving - exclude fields that were handled separately (not on main model)
        fields_to_update = {k: v for k, v in updates.items() 
                           if k not in ('discount', 'note', 'stock_restored')}
        
        # Save the existing object (UPDATE operation, not CREATE)
        if fields_to_update:
            obj.save(update_fields=list(fields_to_update.keys()))
        logger.info(f'{record_type.capitalize()} UPDATED (not created): ID {record_id}, Updates: {updates}')
        return JsonResponse({'success': True, 'message': 'Record updated successfully', 'updated': updates})

    except Exception as e:
        logger.error(f'Update record error: {e}', exc_info=True)
        return JsonResponse({'success': False, 'message': f'Failed to update record: {str(e)}'}, status=500)

# ---
# API endpoint to return the current cart count as JSON
from django.http import JsonResponse

def cart_count_api(request):
    """API endpoint to return the current cart count as JSON."""
    cart_count = 0
    if request.user.is_authenticated:
        from django.db.models import Sum
        cart_count = (
            Cart.objects.filter(User=request.user).aggregate(total=Sum('Quantity'))['total']
            or 0
        )
    else:
        session_cart = request.session.get('cart', {})
        if isinstance(session_cart, dict):
            cart_count = sum(session_cart.values())
        elif isinstance(session_cart, list):
            cart_count = len(session_cart)
    return JsonResponse({'cart_count': cart_count})

def eyeglasses(request):
    return render(request, "eyeglasses.html")

def eyeglassesmen(request):
    return render(request, "eyeglassesmen.html")

def eyeglasseswomen(request):
    return render(request, "eyeglasseswomen.html")

from django.shortcuts import render, get_object_or_404
from .models import Company

def admin_company_detail(request, company_id):
    company = get_object_or_404(Company, Company_id=company_id)
    return render(request, 'admin_company_detail.html', {'company': company})


# ==================== Purchase Management API ====================

@require_http_methods(["POST"])
def api_create_purchase(request):
    """
    API endpoint to create a new purchase from supplier.
    Automatically updates product stock through signals.
    """
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'success': False, 'message': 'Unauthorized'}, status=403)
    
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        supplier_id = data.get('supplier_id')
        purchase_date = data.get('purchase_date')
        items = data.get('items', [])  # List of {product_id, quantity, price}
        
        if not supplier_id:
            return JsonResponse({'success': False, 'message': 'Supplier is required'}, status=400)
        if not items:
            return JsonResponse({'success': False, 'message': 'At least one item is required'}, status=400)
        
        # Get supplier
        try:
            supplier = Supplier.objects.get(Supplier_id=supplier_id)
        except Supplier.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Supplier not found'}, status=404)
        
        # Calculate totals
        subtotal = sum(int(item.get('quantity', 0)) * int(item.get('price', 0)) for item in items)
        gst = int(subtotal * 18 / 100)
        total = subtotal + gst
        
        # Get next purchase ID
        last_purchase = Purchase.objects.all().order_by('-Purchase_id').first()
        new_purchase_id = (last_purchase.Purchase_id if last_purchase else 1000) + 1
        
        # Create purchase
        from django.utils import timezone
        purchase = Purchase.objects.create(
            Purchase_id=new_purchase_id,
            Purchase_Date=timezone.now().date() if not purchase_date else purchase_date,
            Total_Amount=total,
            GST=gst,
            Supplier=supplier
        )
        
        # Create purchase details (signals will handle stock updates)
        for item in items:
            product_id = item.get('product_id')
            quantity = int(item.get('quantity', 0))
            price = int(item.get('price', 0))
            
            try:
                product = Product.objects.get(Product_id=product_id)
                Purchase_Details.objects.create(
                    Purchase=purchase,
                    Product=product,
                    Quantity=quantity,
                    Price=price
                )
            except Product.DoesNotExist:
                logger.warning(f'Product {product_id} not found for purchase detail')
                continue
        
        return JsonResponse({
            'success': True,
            'message': 'Purchase created successfully',
            'purchase_id': purchase.Purchase_id
        })
    
    except Exception as e:
        logger.error(f'Create purchase error: {e}', exc_info=True)
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_purchase_return(request):
    """
    API endpoint to create a purchase return (return to supplier).
    Automatically reduces product stock through signals.
    """
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'success': False, 'message': 'Unauthorized'}, status=403)
    
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        purchase_id = data.get('purchase_id')
        return_details = data.get('return_details', '')
        items = data.get('items', [])  # List of {product_id, quantity}
        
        if not purchase_id:
            return JsonResponse({'success': False, 'message': 'Purchase is required'}, status=400)
        if not items:
            return JsonResponse({'success': False, 'message': 'At least one item is required'}, status=400)
        
        # Get purchase
        try:
            purchase = Purchase.objects.get(Purchase_id=purchase_id)
        except Purchase.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Purchase not found'}, status=404)
        
        # Get next purchase return ID
        last_return = Purchase_Return.objects.all().order_by('-Purchase_Return_Id').first()
        new_return_id = (last_return.Purchase_Return_Id if last_return else 1000) + 1
        
        # Create purchase return
        from django.utils import timezone
        purchase_return = Purchase_Return.objects.create(
            Purchase_Return_Id=new_return_id,
            Purchase_Return_Date=timezone.now().date(),
            Purchase_Return_Details=return_details,
            Purchase=purchase
        )
        
        # Create purchase return details (signals will handle stock updates)
        for item in items:
            product_id = item.get('product_id')
            quantity = int(item.get('quantity', 0))
            
            try:
                product = Product.objects.get(Product_id=product_id)
                Purchase_Return_Details.objects.create(
                    Purchase_Return=purchase_return,
                    Product=product,
                    Quantity=quantity
                )
            except Product.DoesNotExist:
                logger.warning(f'Product {product_id} not found for purchase return detail')
                continue
        
        return JsonResponse({
            'success': True,
            'message': 'Purchase return created successfully',
            'return_id': purchase_return.Purchase_Return_Id
        })
    
    except Exception as e:
        logger.error(f'Create purchase return error: {e}', exc_info=True)
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_http_methods(["POST"])
def api_create_order_return(request):
    """
    API endpoint to create an order return (customer returns).
    Automatically restores product stock through signals.
    """
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'success': False, 'message': 'Unauthorized'}, status=403)
    
    try:
        data = json.loads(request.body)
        
        # Validate required fields
        order_id = data.get('order_id')
        return_description = data.get('return_description', '')
        items = data.get('items', [])  # List of {product_id, quantity}
        
        if not order_id:
            return JsonResponse({'success': False, 'message': 'Order is required'}, status=400)
        if not items:
            return JsonResponse({'success': False, 'message': 'At least one item is required'}, status=400)
        
        # Get order
        try:
            order = Order.objects.get(Order_id=order_id)
        except Order.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Order not found'}, status=404)
        
        # Get next return order ID
        last_return = Return_Order.objects.all().order_by('-Return_Order_Id').first()
        new_return_id = (last_return.Return_Order_Id if last_return else 1000) + 1
        
        # Create return order
        from django.utils import timezone
        return_order = Return_Order.objects.create(
            Return_Order_Id=new_return_id,
            Return_Order_Date=timezone.now().date(),
            Return_Order_Description=return_description,
            Order=order
        )
        
        # Create return order details (signals will handle stock updates)
        for item in items:
            product_id = item.get('product_id')
            quantity = int(item.get('quantity', 0))
            
            try:
                product = Product.objects.get(Product_id=product_id)
                Return_Order_Details.objects.create(
                    Return_Order=return_order,
                    Product=product,
                    Quantity=quantity
                )
            except Product.DoesNotExist:
                logger.warning(f'Product {product_id} not found for return order detail')
                continue
        
        return JsonResponse({
            'success': True,
            'message': 'Order return created successfully',
            'return_id': return_order.Return_Order_Id
        })
    
    except Exception as e:
        logger.error(f'Create order return error: {e}', exc_info=True)
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


def api_get_items(request):
    """API endpoint to get list of items for edit dropdowns."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'success': False, 'message': 'Unauthorized'}, status=403)

    try:
        item_type = request.GET.get('type', '').lower()
        
        # Model mapping
        model_map = {
            'product': (Product, 'Product_id', 'Product_name'),
            'category': (Product_Category, 'Category_id', 'Category_name'),
            'subcategory': (Product_Sub_Category, 'Sub_Category_id', 'Sub_Category_name'),
            'brand': (Product_Brand, 'Brand_id', 'Brand_name'),
            'image': (Image, 'image_id', 'image'),
            'offer': (Offer, 'Offer_id', 'Offer_name'),
            'order': (Order, 'Order_id', 'Order_id'),
            'supplier': (Supplier, 'Supplier_id', 'Supplier_name'),
            'area': (Area, 'area_id', 'area_name'),
            'city': (City, 'city_id', 'city_name'),
        }
        
        if item_type not in model_map:
            return JsonResponse({'success': False, 'message': 'Invalid type'}, status=400)
        
        model_cls, id_field, name_field = model_map[item_type]
        
        # Get items from database
        items = []
        queryset = model_cls.objects.all()[:100]  # Limit to 100 items
        
        for obj in queryset:
            try:
                item_id = str(getattr(obj, id_field))
                item_name = str(getattr(obj, name_field, str(obj)))
                items.append({
                    'id': item_id,
                    'name': item_name[:50]  # Limit name length
                })
            except AttributeError:
                continue
        
        return JsonResponse({
            'success': True,
            'items': items
        })
    
    except Exception as e:
        logger.error(f'Get items error: {e}', exc_info=True)
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


def api_get_item_details(request, item_type, item_id):
    """API endpoint to get detailed information about an item for editing."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'success': False, 'message': 'Unauthorized'}, status=403)

    try:
        item_type = item_type.lower()
        
        # Model mapping
        model_map = {
            'product': Product,
            'category': Product_Category,
            'subcategory': Product_Sub_Category,
            'brand': Product_Brand,
            'image': Image,
            'offer': Offer,
            'order': Order,
            'supplier': Supplier,
            'area': Area,
            'city': City,
        }
        
        if item_type not in model_map:
            return JsonResponse({'success': False, 'message': 'Invalid type'}, status=400)
        
        model_cls = model_map[item_type]
        
        # Get the object
        try:
            obj = model_cls.objects.get(pk=item_id)
        except model_cls.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Item not found'}, status=404)
        
        # Build response data based on type
        data = {'id': item_id}
        
        if item_type == 'product':
            data['product_name'] = getattr(obj, 'Product_name', '')
            data['description'] = getattr(obj, 'Product_Description', '')
            data['price'] = float(getattr(obj, 'Product_Price', 0))
            data['quantity_in_stock'] = int(getattr(obj, 'Quantity_In_Stock', 0))
        
        elif item_type == 'category':
            data['category_name'] = getattr(obj, 'Category_name', '')
            data['description'] = getattr(obj, 'Category_Description', '')
        
        elif item_type == 'subcategory':
            data['subcategory_name'] = getattr(obj, 'Sub_Category_name', '')
            data['description'] = getattr(obj, 'Sub_Category_Description', '')
        
        elif item_type == 'brand':
            data['brand_name'] = getattr(obj, 'Brand_name', '')
        
        elif item_type == 'offer':
            data['offer_name'] = getattr(obj, 'Offer_name', '')
            data['discount_value'] = float(getattr(obj, 'Discount_Value', 0))
        
        elif item_type == 'supplier':
            data['supplier_name'] = getattr(obj, 'Supplier_name', '')
            data['supplier_phone'] = getattr(obj, 'Supplier_Phone', '')
        
        elif item_type == 'area':
            data['area_name'] = getattr(obj, 'area_name', '')
            data['area_pincode'] = getattr(obj, 'area_pincode', '')
        
        elif item_type == 'city':
            data['city_name'] = getattr(obj, 'city_name', '')
        
        else:
            # For other types, try to get common fields
            for field in obj._meta.fields:
                field_name = field.name
                if not field_name.startswith('_') and field_name != 'pk':
                    try:
                        data[field_name] = str(getattr(obj, field_name, ''))
                    except:
                        pass
        
        return JsonResponse({
            'success': True,
            'data': data
        })
    
    except Exception as e:
        logger.error(f'Get item details error: {e}', exc_info=True)
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


