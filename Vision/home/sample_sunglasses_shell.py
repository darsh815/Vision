from vision.home.models import Product, Product_Brand, Product_Sub_Category, Product_Category, Image

# Generate 5 sample sunglasses for men
brand, _ = Product_Brand.objects.get_or_create(Brand_id=1, defaults={'Brand_Name': 'Rayban'})
cat, _ = Product_Category.objects.get_or_create(Category_id=1, defaults={'Category_Name': 'Sun Glass'})
sub, _ = Product_Sub_Category.objects.get_or_create(Sub_id=1, defaults={'Sub_Name': 'Men', 'Category': cat})

for i in range(5):
    p, _ = Product.objects.get_or_create(
        Product_id=1000+i,
        defaults={
            'Product_Price': 1000 + i*100,
            'Quantity_In_Stock': 10,
            'Product_Description': f'Stylish Men Sunglass {i+1}',
            'Brand_id': brand,
            'Sub_id': sub,
        }
    )
    Image.objects.get_or_create(Image_id=2000+i, defaults={'Product': p, 'Image': 'home/images/sample.jpg'})
print('Sample sunglasses for men created.')
