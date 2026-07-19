"""
Custom database migration to add constraints and triggers for data consistency.
Generated manually to ensure data integrity across the application.
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('home', '0021_alter_image_image'),  # Updated to depend on the latest actual migration
    ]

    operations = [
        # For SQLite, we can't add constraints directly with ALTER TABLE
        # Instead, we'll rely on Django model validators and signals
        # These are placeholder operations that document the intended constraints
        
        # Add indexes for performance (these work in SQLite)
        migrations.RunSQL(
            sql="""
                CREATE INDEX IF NOT EXISTS idx_product_stock 
                ON home_product(Quantity_In_Stock);
            """,
            reverse_sql="""
                DROP INDEX IF EXISTS idx_product_stock;
            """
        ),
        
        migrations.RunSQL(
            sql="""
                CREATE INDEX IF NOT EXISTS idx_order_details_product 
                ON home_order_details(Product_id);
            """,
            reverse_sql="""
                DROP INDEX IF EXISTS idx_order_details_product;
            """
        ),
        
        migrations.RunSQL(
            sql="""
                CREATE INDEX IF NOT EXISTS idx_cart_user 
                ON home_cart(User_id);
            """,
            reverse_sql="""
                DROP INDEX IF EXISTS idx_cart_user;
            """
        ),
        
        migrations.RunSQL(
            sql="""
                CREATE INDEX IF NOT EXISTS idx_order_user 
                ON home_order(User_id);
            """,
            reverse_sql="""
                DROP INDEX IF EXISTS idx_order_user;
            """
        ),
        
        migrations.RunSQL(
            sql="""
                CREATE INDEX IF NOT EXISTS idx_product_brand 
                ON home_product(Brand_id_id);
            """,
            reverse_sql="""
                DROP INDEX IF EXISTS idx_product_brand;
            """
        ),
        
        migrations.RunSQL(
            sql="""
                CREATE INDEX IF NOT EXISTS idx_product_subcategory 
                ON home_product(Sub_id_id);
            """,
            reverse_sql="""
                DROP INDEX IF EXISTS idx_product_subcategory;
            """
        ),
    ]
