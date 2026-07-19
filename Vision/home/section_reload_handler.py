"""Handler for reloading section data without page refresh"""

from django.http import JsonResponse
from django.template.loader import render_to_string
from .models import City, Area, Product, Product_Category, Product_Sub_Category, Product_Brand, Product_Feature, Product_Feature_Details, Supplier, Company


def get_section_data(request):
    """API endpoint to get updated section data for AJAX reloading"""
    section = request.GET.get('section', '').replace('section-', '')
    
    try:
        data = None
        
        if section == 'cities':
            cities = City.objects.all().order_by('City_id')
            html = render_section_cities(cities)
        elif section == 'areas':
            areas = Area.objects.all().select_related('City').order_by('Area_Pincode')
            html = render_section_areas(areas)
        elif section == 'suppliers':
            suppliers = Supplier.objects.all().select_related('Area_Pincode').order_by('Supplier_id')
            html = render_section_suppliers(suppliers)
        elif section == 'categories':
            categories = Product_Category.objects.all().order_by('Category_id')
            html = render_section_categories(categories)
        elif section == 'subcategories':
            subcategories = Product_Sub_Category.objects.all().select_related('Category').order_by('Sub_id')
            html = render_section_subcategories(subcategories)
        elif section == 'brands':
            brands = Product_Brand.objects.all().order_by('Brand_id')
            html = render_section_brands(brands)
        elif section == 'products':
            products = Product.objects.all().select_related('Brand_id', 'Sub_id__Category').order_by('Product_id')
            html = render_section_products(products)
        elif section == 'features':
            features = Product_Feature.objects.all().order_by('Feature_id')
            html = render_section_features(features)
        elif section == 'feature-details':
            feature_details = Product_Feature_Details.objects.all().select_related('Product', 'Feature').order_by('id')
            html = render_section_feature_details(feature_details)
        elif section == 'company':
            companies = Company.objects.all()
            html = render_section_company(companies)
        else:
            return JsonResponse({'success': False, 'message': 'Unknown section'}, status=400)
        
        return JsonResponse({
            'success': True,
            'html': html
        })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error loading section data: {str(e)}'
        }, status=500)


def render_section_cities(cities):
    """Render cities table rows"""
    rows = ''
    for city in cities:
        rows += f'''
            <tr>
                <td>#{city.City_id}</td>
                <td>{city.City_Name}</td>
                <td>

                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "city", "{city.City_id}", {{name: "{city.City_Name}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "city", "{city.City_id}", "{city.City_Name}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="3" class="empty-state"><i class="fas fa-city"></i><p>No cities found</p></td></tr>'


def render_section_areas(areas):
    """Render areas table rows"""
    rows = ''
    for area in areas:
        city_name = area.City.City_Name if area.City else '-'
        rows += f'''
            <tr>
                <td>#{area.Area_Pincode}</td>
                <td>{area.Area_Name}</td>
                <td>{city_name}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "area", "{area.Area_Pincode}", {{name: "{area.Area_Name}", pincode: "{area.Area_Pincode}", city_id: "{area.City.City_id if area.City else ''}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "area", "{area.Area_Pincode}", "{area.Area_Name}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="4" class="empty-state"><i class="fas fa-location"></i><p>No areas found</p></td></tr>'


def render_section_categories(categories):
    """Render categories table rows"""
    rows = ''
    for category in categories:
        rows += f'''
            <tr>
                <td>#{category.Category_id}</td>
                <td>{category.Category_Name}</td>
                <td>

                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "category", "{category.Category_id}", {{name: "{category.Category_Name}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "category", "{category.Category_id}", "{category.Category_Name}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="3" class="empty-state"><i class="fas fa-folder"></i><p>No categories found</p></td></tr>'


def render_section_subcategories(subcategories):
    """Render subcategories table rows"""
    rows = ''
    for sub in subcategories:
        category_name = sub.Category.Category_Name if sub.Category else '-'
        rows += f'''
            <tr>
                <td>#{sub.Sub_id}</td>
                <td>{sub.Sub_Name}</td>
                <td>{category_name}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "subcategory", "{sub.Sub_id}", {{name: "{sub.Sub_Name}", category_id: "{sub.Category.Category_id if sub.Category else ''}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "subcategory", "{sub.Sub_id}", "{sub.Sub_Name}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="4" class="empty-state"><i class="fas fa-list"></i><p>No subcategories found</p></td></tr>'


def render_section_brands(brands):
    """Render brands table rows"""
    rows = ''
    for brand in brands:
        rows += f'''
            <tr>
                <td>#{brand.Brand_id}</td>
                <td>{brand.Brand_Name}</td>
                <td>

                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "brand", "{brand.Brand_id}", {{name: "{brand.Brand_Name}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "brand", "{brand.Brand_id}", "{brand.Brand_Name}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="3" class="empty-state"><i class="fas fa-tag"></i><p>No brands found</p></td></tr>'


def render_section_products(products):
    """Render products table rows"""
    rows = ''
    for product in products:
        brand_name = product.Brand_id.Brand_Name if product.Brand_id else '-'
        category_name = product.Sub_id.Category.Category_Name if product.Sub_id and product.Sub_id.Category else '-'
        sub_name = product.Sub_id.Sub_Name if product.Sub_id else '-'
        price = product.Product_Price or '0'
        stock = product.Quantity_In_Stock or '0'
        desc = product.Product_Description or '-'
        
        rows += f'''
            <tr>
                <td>#{product.Product_id}</td>
                <td>{desc}</td>
                <td>{brand_name}</td>
                <td>{category_name}</td>
                <td>{sub_name}</td>
                <td>Rs.{price}</td>
                <td>{stock}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "product", "{product.Product_id}", {{id: "{product.Product_id}", description: "{desc}", brand_id: "{product.Brand_id.Brand_id if product.Brand_id else ''}", category_id: "{product.Sub_id.Category.Category_id if product.Sub_id and product.Sub_id.Category else ''}", sub_id: "{product.Sub_id.Sub_id if product.Sub_id else ''}", price: "{price}", quantity_in_stock: "{stock}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "product", "{product.Product_id}", "{desc}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="8" class="empty-state"><i class="fas fa-product"></i><p>No products found</p></td></tr>'


def render_section_features(features):
    """Render features table rows"""
    rows = ''
    for feature in features:
        disposability = feature.Disposability if feature.Disposability else '-'
        lens_color = feature.Lens_Color if feature.Lens_Color else '-'
        lens_technology = feature.Lens_Technology if feature.Lens_Technology else '-'
        rows += f'''
            <tr>
                <td>#{feature.Feature_id}</td>
                <td>{feature.Frame_Shape}</td>
                <td>{feature.Frame_Size}</td>
                <td>{feature.Frame_Material}</td>
                <td>{disposability}</td>
                <td>{lens_color}</td>
                <td>{lens_technology}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "feature", "{feature.Feature_id}", {{frame_color: "{feature.Frame_Color}", frame_shape: "{feature.Frame_Shape}", frame_size: "{feature.Frame_Size}", frame_material: "{feature.Frame_Material}", disposability: "{disposability}", lens_color: "{lens_color}", lens_technology: "{lens_technology}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "feature", "{feature.Feature_id}", "{feature.Frame_Color} {feature.Frame_Shape}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="8" class="empty-state"><i class="fas fa-star"></i><p>No features found</p></td></tr>'

def render_section_suppliers(suppliers):
    """Render suppliers table rows"""
    rows = ''
    for supplier in suppliers:
        area_name = supplier.Area_Pincode.Area_Name if supplier.Area_Pincode else '-'
        rows += f'''
            <tr>
                <td>#{supplier.Supplier_id}</td>
                <td>{supplier.Supplier_Name}</td>
                <td>{supplier.Supplier_Email}</td>
                <td>{supplier.Supplier_MobileNo}</td>
                <td>{supplier.Supplier_Address}</td>
                <td>{area_name}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "supplier", "{supplier.Supplier_id}", {{supplier_name: "{supplier.Supplier_Name}", email: "{supplier.Supplier_Email}", phone: "{supplier.Supplier_MobileNo}", address: "{supplier.Supplier_Address}", area_pincode: "{supplier.Area_Pincode.Area_Pincode if supplier.Area_Pincode else ''}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "supplier", "{supplier.Supplier_id}", "{supplier.Supplier_Name}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="7" class="empty-state"><i class="fas fa-truck"></i><p>No suppliers found</p></td></tr>'

def render_section_feature_details(feature_details):
    """Render feature details table rows"""
    rows = ''
    for detail in feature_details:
        feature_id = detail.Feature.Feature_id if detail.Feature else '-'
        product_id = detail.Product.Product_id if detail.Product else '-'
        rows += f'''
            <tr>
                <td>#{feature_id}</td>
                <td>{product_id}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "feature_detail", "{detail.id}", {{product_id: "{product_id}", feature_id: "{feature_id}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "feature_detail", "{detail.id}", "Feature Detail #{detail.id}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="3" class="empty-state"><i class="fas fa-sliders-h"></i><p>No feature details found</p></td></tr>'


def render_section_company(companies):
    """Render company information table rows"""
    rows = ''
    for company in companies:
        area_name = company.Area_Pincode.Area_Name if company.Area_Pincode else '-'
        rows += f'''
            <tr data-record-type="company" data-record-id="{company.Company_id}">
                <td>#{company.Company_id}</td>
                <td>{company.Company_Name}</td>
                <td>{company.Company_Address}</td>
                <td>{company.Company_Mobile}</td>
                <td>{company.Company_Email}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick='editRecord(this, "company", "{company.Company_id}", {{company_name: "{company.Company_Name}", company_address: "{company.Company_Address}", company_mobile: "{company.Company_Mobile}", company_email: "{company.Company_Email}", gst_no: "{company.GST_No}", area_pincode: "{company.Area_Pincode.Area_Pincode if company.Area_Pincode else ""}"}})'><i class="fas fa-edit"></i></button>
                    <button class="btn btn-sm btn-danger" onclick='deleteRecord(this, "company", "{company.Company_id}", "{company.Company_Name}")'><i class="fas fa-trash"></i></button>
                </td>
            </tr>
        '''
    return rows if rows else '<tr><td colspan="6" class="empty-state"><i class="fas fa-building"></i><p>No company information found</p></td></tr>'