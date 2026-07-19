from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=30, blank=True, null=True)
    gender = models.CharField(max_length=16, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    pincode = models.CharField(max_length=20, blank=True, null=True)
    # OTP fields for password reset
    otp_code = models.CharField(max_length=10, blank=True, null=True)
    otp_created = models.DateTimeField(blank=True, null=True)
    # OTP attempt tracking
    otp_attempts = models.IntegerField(default=0)
    otp_locked_until = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Profile for {self.user.username}"

class City(models.Model):
    City_id = models.IntegerField(primary_key=True)
    City_Name = models.CharField(max_length=25)

    def __str__(self):
        return self.City_Name

class Area(models.Model):
    Area_Pincode = models.IntegerField(primary_key=True)
    Area_Name = models.CharField(max_length=25)
    City = models.ForeignKey(City, on_delete=models.CASCADE,null=True)

    def __str__(self):
        return self.Area_Name
    
class Company(models.Model):
    Company_id = models.AutoField(primary_key=True)
    Company_Name = models.CharField(max_length=50)
    Company_Mobile = models.IntegerField()
    Company_Address = models.CharField(max_length=100)
    Company_Email = models.CharField(max_length=25)
    GST_No = models.CharField(max_length=15)
    Area_Pincode = models.ForeignKey(Area, on_delete=models.CASCADE,null=True)

    def __str__(self):
        return self.Company_Name
    
class Supplier(models.Model):
    Supplier_id = models.AutoField(primary_key=True)
    Supplier_Name = models.CharField(max_length=25)
    Supplier_Email = models.CharField(max_length=25)
    Supplier_MobileNo = models.IntegerField()
    Supplier_Address = models.CharField(max_length=100)
    Area_Pincode = models.ForeignKey(Area, on_delete=models.CASCADE,null=True)

    def __str__(self):
        return self.Supplier_Name

class Product_Brand(models.Model):
    Brand_id = models.IntegerField(primary_key=True)
    Brand_Name = models.CharField(max_length=60)

    def __str__(self):
        return self.Brand_Name


class Product_Category(models.Model):
    Category_id = models.IntegerField(primary_key=True)
    Category_Name = models.CharField(max_length=25)

    def __str__(self):
        return self.Category_Name

class Product_Sub_Category(models.Model):
    Sub_id = models.IntegerField(primary_key=True)
    Sub_Name = models.CharField(max_length=15)
    Category = models.ForeignKey(Product_Category, on_delete=models.CASCADE, null=True)

    def __str__(self):
        return self.Sub_Name

class Product(models.Model):
    Product_id = models.IntegerField(primary_key=True)
    Product_Price = models.IntegerField(null=True)
    Quantity_In_Stock = models.IntegerField(null=True)
    Product_Description = models.CharField(max_length=200,null=True)
    Brand_id = models.ForeignKey(Product_Brand, on_delete=models.CASCADE, null=True)
    Sub_id = models.ForeignKey(Product_Sub_Category, on_delete=models.CASCADE, null=True)

    def __str__(self):
        return self.Product_id.__str__()

class Product_Feature(models.Model):
    Feature_id = models.IntegerField(primary_key=True)
    Frame_Color = models.CharField(max_length=15,null=False,blank=False)
    Frame_Shape = models.CharField(max_length=10,null=False,blank=False)
    Frame_Size = models.CharField(max_length=10,null=False,blank=False)
    Frame_Material = models.CharField(max_length=20,null=False,blank=False)
    Disposability=models.CharField(max_length=10,null=True,blank=True)
    Lens_Color= models.CharField(max_length=15,null=True,blank=True)
    Lens_Technology= models.CharField(max_length=20,null=True,blank=True)


    def __str__(self):
        return f"Feature {self.Feature_id}" 

class Product_Feature_Details(models.Model):
    Product = models.ForeignKey(Product, on_delete=models.CASCADE)
    Feature = models.ForeignKey(Product_Feature, on_delete=models.CASCADE,null=True)
    def __str__(self):
        feature_id = self.Feature.Feature_id if self.Feature else 'N/A'
        product_id = self.Product.Product_id if self.Product else 'N/A'
        return f"Detail of {feature_id} for Product {product_id}"

# Image validator placed at module level
def validate_image_extension(value):
    import os
    ext = os.path.splitext(value.name)[1]
    valid_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp']
    if not ext.lower() in valid_extensions:
        raise ValidationError('Unsupported file extension. Allowed: jpg, jpeg, png, gif, webp')


class Image(models.Model):
    Image_id = models.IntegerField(primary_key=True)
    image = models.ImageField(upload_to='home/images', blank=True, null=True, validators=[validate_image_extension])
    Product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True)

    def __str__(self):
        prod = self.Product.Product_id if self.Product else 'N/A'
        return f"Image {self.Image_id} for Product {prod}"

class Offer(models.Model):
    Offer_id = models.IntegerField(primary_key=True)
    Offer_Name = models.CharField(max_length=25)
    Start_Date = models.DateField()
    End_Date = models.DateField()
    Is_Active = models.BooleanField(default=True)


class Product_Has_Offer(models.Model):
    Discount = models.FloatField()
    Product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True)
    Offer = models.ForeignKey(Offer, on_delete=models.CASCADE, null=True)
    def __str__(self):
        offer_name = self.Offer.Offer_Name if self.Offer else 'Offer'
        product_id = self.Product.Product_id if self.Product else 'N/A'
        return f"{offer_name} for Product {product_id}"

class Cart(models.Model):
    Quantity = models.IntegerField()
    Price = models.IntegerField()
    User = models.ForeignKey(User, on_delete=models.CASCADE,null=True)
    Product = models.ForeignKey(Product, on_delete=models.CASCADE,null=True)
    def __str__(self):
        prod_desc = self.Product.Product_Description if (self.Product and getattr(self.Product, 'Product_Description', None)) else 'N/A'
        username = self.User.username if self.User else 'Anonymous'
        return f"Cart item: {prod_desc} for User {username}"
    
class Wishlist(models.Model):
    Product = models.ForeignKey(Product, on_delete=models.CASCADE)
    User = models.ForeignKey(User, on_delete=models.CASCADE)
    Wdate = models.DateField()
    def __str__(self):
        return f"Wishlist item: {self.Product.Product_Description} for User {self.User.username}"

class Rating_And_Feedback(models.Model):
    Rating = models.IntegerField()
    Feedback_Date = models.DateField(null=True, blank=True)
    Feedback_Details = models.CharField(max_length=100,null=True, blank=True)
    User = models.ForeignKey(User, on_delete=models.CASCADE)
    Product = models.ForeignKey(Product, on_delete=models.CASCADE)
    def __str__(self):
        return f"Rating {self.Rating} for Product {self.Product.Product_Description} by User {self.User.username}"

class Order(models.Model):
    Order_id = models.IntegerField(primary_key=True)
    Order_Date = models.DateField()
    Order_Amount = models.IntegerField()
    Is_Cancel_Order = models.IntegerField()
    Order_Status = models.CharField(max_length=15)
    Order_Location = models.CharField(max_length=20)
    GST = models.IntegerField()
    User = models.ForeignKey(User, on_delete=models.CASCADE)
    def __str__(self):
        return f"Order {self.Order_id} by User {self.User.username}"


class Order_Details(models.Model):
    Quantity = models.IntegerField()
    Price = models.IntegerField()
    Order = models.ForeignKey(Order, on_delete=models.CASCADE)
    Product = models.ForeignKey(Product, on_delete=models.CASCADE)
    def __str__(self):
        return f"Order Detail for Order {self.Order.Order_id} - Product {self.Product.Product_Description}"

class Return_Order(models.Model):
    Return_Order_Id = models.IntegerField(primary_key=True)
    Return_Order_Date = models.DateField()
    Return_Order_Description = models.CharField(max_length=200)
    Order = models.ForeignKey(Order, on_delete=models.CASCADE)
    def __str__(self):
        return f"Return Order {self.Return_Order_Id} for Order {self.Order.Order_id}"


class Return_Order_Details(models.Model):
    Quantity = models.IntegerField()
    Return_Order = models.ForeignKey(Return_Order, on_delete=models.CASCADE)
    Product = models.ForeignKey(Product, on_delete=models.CASCADE)
    def __str__(self):
        return f"Return Order Detail for Return Order {self.Return_Order.Return_Order_Id} - Product {self.Product.Product_Description}"
    
class Purchase(models.Model):
    Purchase_id = models.IntegerField(primary_key=True)
    Purchase_Date = models.DateField()
    Total_Amount = models.IntegerField()
    GST = models.IntegerField()
    Supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE)
    def __str__(self):
        return f"Purchase {self.Purchase_id} from Supplier {self.Supplier.Supplier_Name}"


class Purchase_Details(models.Model):
    Quantity = models.IntegerField()
    Price = models.IntegerField()
    Purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE)
    Product = models.ForeignKey(Product, on_delete=models.CASCADE)
    def __str__(self):
        return f"Purchase Detail for Purchase {self.Purchase.Purchase_id} - Product {self.Product.Product_Description}"


class Purchase_Return(models.Model):
    Purchase_Return_Id = models.IntegerField(primary_key=True)
    Purchase_Return_Date = models.DateField()
    Purchase_Return_Details = models.CharField(max_length=50)
    Purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE)
    def __str__(self):
        return f"Purchase Return {self.Purchase_Return_Id} for Purchase {self.Purchase.Purchase_id}"


class Purchase_Return_Details(models.Model):
    Quantity = models.IntegerField()
    Purchase_Return = models.ForeignKey(Purchase_Return, on_delete=models.CASCADE)
    Product = models.ForeignKey(Product, on_delete=models.CASCADE)
    def __str__(self):
        return f"Purchase Return Detail for Purchase Return {self.Purchase_Return.Purchase_Return_Id} - Product {self.Product.Product_Description}"


class Payment(models.Model):
    Payment_id = models.IntegerField(primary_key=True)
    Payment_Status = models.CharField(max_length=20)
    Payment_Date = models.DateField()
    Payment_Mode = models.CharField(max_length=20)
    Order = models.ForeignKey(Order, on_delete=models.CASCADE)
    Purchase = models.ForeignKey(Purchase, null=True, blank=True, on_delete=models.SET_NULL)
    def __str__(self):
        return f"Payment {self.Payment_id} for Order {self.Order.Order_id}"

class Complain(models.Model):
    Complain_id = models.IntegerField(primary_key=True)
    User_Name= models.CharField(max_length=25)
    User_Email= models.CharField(max_length=25)
    Complain_Subject = models.CharField(max_length=25)
    Complain_Description = models.CharField(max_length=100)
    Complain_Date = models.DateField()
    def __str__(self):
        return f"Complain {self.Complain_id} by {self.User_Name}"
   
class Complain_Response(models.Model):
    Response_id = models.IntegerField(primary_key=True)
    Response_Description = models.CharField(max_length=100)
    Complain_Status = models.CharField(max_length=15)
    Complain = models.ForeignKey(Complain, on_delete=models.CASCADE)
    def __str__(self):
        return f"Response {self.Response_id} for Complain {self.Complain.Complain_id}"


class Coupon(models.Model):
    COUPON_TYPES = (
        ('percent', 'Percentage'),
        ('flat', 'Flat Amount'),
        ('shipping', 'Shipping'),
    )

    code = models.CharField(max_length=64, unique=True)
    discount_type = models.CharField(max_length=20, choices=COUPON_TYPES)
    value = models.FloatField(help_text='Percentage for percent type, flat amount for flat, ignored for shipping')
    is_active = models.BooleanField(default=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Coupon {self.code} ({self.discount_type} {self.value})"
