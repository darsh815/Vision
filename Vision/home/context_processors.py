
from .models import Company, Cart, Wishlist

def company_context(request):
    """Provide the first Company record to all templates as `company`.
    Safe to use when table is empty.
    """
    company = Company.objects.all().first()
    return {"company": company}

def session_type(request):
    """Provide session type flags to all templates."""
    # Get session flags with defaults
    is_admin_session = request.session.get('is_admin_session', False)
    is_client_session = request.session.get('is_client_session', False)
    
    # If user is authenticated but no session flags are set
    if request.user.is_authenticated and not is_admin_session and not is_client_session:
        # Check if user is staff/admin - if so, treat as admin session
        if request.user.is_staff or request.user.is_superuser:
            is_admin_session = True
            is_client_session = False
            request.session['is_admin_session'] = True
            request.session['is_client_session'] = False
        else:
            # Regular user - treat as client session
            is_client_session = True
            request.session['is_client_session'] = True
            request.session['is_admin_session'] = False
    
    return {
        'is_admin_session': is_admin_session,
        'is_client_session': is_client_session
    }

def cart_count(request):
    """Provide the total quantity of products in the cart for the current user as `cart_count`. Supports anonymous users via session."""
    if request.user.is_authenticated:
        from django.db.models import Sum
        result = Cart.objects.filter(User=request.user).aggregate(total=Sum('Quantity'))
        count = result['total'] or 0
    else:
        # For anonymous users, expect cart in session as a dict: {product_id: quantity, ...}
        cart = request.session.get('cart', {})
        if isinstance(cart, dict):
            count = sum(cart.values())
        else:
            count = 0
    return {"cart_count": count}


def wishlist_count(request):
    """Provide the total number of products in the wishlist for the current user as `wishlist_count`. Supports anonymous users via session."""
    if request.user.is_authenticated:
        count = Wishlist.objects.filter(User=request.user).count()
    else:
        session_wishlist = request.session.get('wishlist', [])
        if isinstance(session_wishlist, list):
            count = len(session_wishlist)
        else:
            count = 0
    return {"wishlist_count": count}