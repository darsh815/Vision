from django.contrib import admin
from django.urls import path
from home import views
from home import api_views
from home.section_reload_handler import get_section_data

urlpatterns = [
    path('', views.index, name='index'),
    path('account/', views.account, name='account'),
    path('account/edit/', views.account_edit, name='account_edit'),
    path('verify-otp/', views.verify_otp, name='verify_otp'),
    path('resend-otp/', views.resend_otp, name='resend_otp'),
    path('verify-email/<str:uidb64>/<str:token>/', views.verify_email, name='verify_email'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password/', views.reset_password, name='reset_password'),
    path('newpassword/', views.newpassword, name='newpassword'),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
    path('Inquiry/', views.inquiry, name='Inquiry'),
    path('inquiry/status/', views.inquiry_status, name='inquiry_status'),
    path('login/', views.login, name='login'),
    path('Admin/', views.admin_login, name='admin_login'),
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-dashboard-data/', views.admin_dashboard, name='admin_dashboard_data'),
    path('settings/', views.admin_settings, name='admin_settings'),
    path('register/', views.register, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('sunglassesmen/', views.sunglassesmen, name='sunglassesmen'),
    path('sunglasseswomen/', views.sunglasseswomen, name='sunglasseswomen'),
    path('eyeglassesmen/', views.eyeglassesmen, name='eyeglassesmen'),
    path('eyeglasseswomen/', views.eyeglasseswomen, name='eyeglasseswomen'),
    path('eyeglasseskid/', views.eyeglasseskid, name='eyeglasseskid'),
    path('eyeglasses/', views.eyeglasses, name='eyeglasses'),
    path('sunglasses/', views.sunglasses, name='sunglasses'),
    path('contactlens/', views.contactlens, name='contactlens'),
    path('computerglasses/', views.computerglasses, name='computerglasses'),
    path('computerglasses/filter/', views.filter_computerglasses, name='filter_computerglasses'),
    path('cart/add/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/', views.update_cart_quantity, name='update_cart_quantity'),
    path('wishlist/count/', views.wishlist_count_api, name='wishlist_count_api'),
    path('cart/remove/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/', views.cart, name='cart'),
    path('checkout/', views.checkout, name='checkout'),
    path('order/receipt/<int:order_id>/', views.order_receipt, name='order_receipt'),
    path('wishlist/', views.wishlist, name='wishlist'),
    path('wishlist/add/', views.add_to_wishlist, name='add_to_wishlist'),
    path('wishlist/remove/', views.remove_from_wishlist, name='remove_from_wishlist'),
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
    path('product/', views.product, name='product'),
    
    # API Endpoints for Admin Dashboard
    path('api/create-user/', views.api_create_user, name='api_create_user'),
    path('api/delete-user/', views.api_delete_user, name='api_delete_user'),
    path('api/delete-record/', views.api_delete_record, name='api_delete_record'),
    path('api/create-product/', views.api_create_product, name='api_create_product'),
    path('api/create-offer/', views.api_create_offer, name='api_create_offer'),
    path('api/create-category/', views.api_create_category, name='api_create_category'),
    path('api/create-subcategory/', views.api_create_subcategory, name='api_create_subcategory'),
    path('api/create-brand/', views.api_create_brand, name='api_create_brand'),
    path('api/create-supplier/', views.api_create_supplier, name='api_create_supplier'),
    path('api/create-city/', views.api_create_city, name='api_create_city'),
    path('api/create-area/', views.api_create_area, name='api_create_area'),
    path('api/create-feature/', views.api_create_feature, name='api_create_feature'),
    path('api/create-feature-detail/', views.api_create_feature_detail, name='api_create_feature_detail'),
    path('api/create-company/', views.api_create_company, name='api_create_company'),
    path('api/update-record/', views.api_update_record, name='api_update_record'),
    path('api/get-section-data/', get_section_data, name='api_get_section_data'),
    
    # Inventory Management API Endpoints
    path('api/create-purchase/', views.api_create_purchase, name='api_create_purchase'),
    path('api/create-purchase-return/', views.api_create_purchase_return, name='api_create_purchase_return'),
    path('api/create-order-return/', views.api_create_order_return, name='api_create_order_return'),
    
    # Edit Dropdown and Item Details API Endpoints
    path('api/get-items/', views.api_get_items, name='api_get_items'),
    
    # API Endpoints for fetching dropdown options and data (specific routes first)
    path('api/get-dropdown-options/', api_views.get_dropdown_options, name='api_get_dropdown_options'),
    path('api/get-product/<int:id>/', api_views.get_product, name='api_get_product'),
    path('api/get-image/<int:id>/', api_views.get_image, name='api_get_image'),
    path('api/get-offer/<int:id>/', api_views.get_offer, name='api_get_offer'),
    path('api/get-company/<int:id>/', api_views.get_company, name='api_get_company'),
    path('api/apply-coupon/', api_views.apply_coupon, name='api_apply_coupon'),
    path('api/active-coupons/', api_views.active_coupons, name='api_active_coupons'),
    
    # Generic API endpoint (must come after specific ones)
    path('api/get-<str:item_type>/<str:item_id>/', views.api_get_item_details, name='api_get_item_details'),
    
    # API Endpoints for Admin Password Reset
    path('api/admin-send-otp/', views.api_admin_send_otp, name='api_admin_send_otp'),
    path('api/admin-verify-otp/', views.api_admin_verify_otp, name='api_admin_verify_otp'),
    path('api/admin-reset-password/', views.api_admin_reset_password, name='api_admin_reset_password'),
    # Cart count API for AJAX badge update
    path('cart/count/', views.cart_count_api, name='cart_count'),
    path('api/product/<int:product_id>/rating/', views.get_product_rating, name='get_product_rating'),
    path('api/create-image/', views.api_create_image, name='api_create_image'),
    path('api/update-image/<int:id>/', views.api_update_image, name='api_update_image'),
    path('api/delete-product-image/', views.delete_product_image, name='api_delete_product_image'),

        # API Endpoints for modal details
        path('api/get-category/<int:id>/', api_views.get_category, name='get_category'),
        path('api/get-subcategory/<int:id>/', api_views.get_subcategory, name='get_subcategory'),
        path('api/get-brand/<int:id>/', api_views.get_brand, name='get_brand'),
        path('api/get-image/<int:id>/', api_views.get_image, name='get_image'),
]