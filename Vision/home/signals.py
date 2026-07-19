"""
Signal handlers to maintain data consistency across the application.
These signals automatically update related data when changes occur.
"""
from django.db.models.signals import post_save, pre_delete, post_delete
from django.dispatch import receiver
from django.db.models import F
from .models import (
    Order, Order_Details, Return_Order, Return_Order_Details,
    Purchase, Purchase_Details, Purchase_Return, Purchase_Return_Details,
    Product, Cart
)
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Order_Details)
def update_stock_on_order(sender, instance, created, **kwargs):
    """
    Automatically reduce product stock when an order detail is created.
    This ensures inventory is updated in real-time when orders are placed.
    """
    if created and instance.Product:
        try:
            # Reduce stock quantity
            Product.objects.filter(
                Product_id=instance.Product.Product_id
            ).update(
                Quantity_In_Stock=F('Quantity_In_Stock') - instance.Quantity
            )
            logger.info(
                f"Stock reduced: Product {instance.Product.Product_id} "
                f"by {instance.Quantity} units (Order {instance.Order.Order_id})"
            )
        except Exception as e:
            logger.error(f"Error updating stock on order: {e}")


@receiver(post_delete, sender=Order_Details)
def restore_stock_on_order_detail_delete(sender, instance, **kwargs):
    """
    Restore product stock when an order detail is deleted.
    This handles order cancellations.
    """
    if instance.Product:
        try:
            Product.objects.filter(
                Product_id=instance.Product.Product_id
            ).update(
                Quantity_In_Stock=F('Quantity_In_Stock') + instance.Quantity
            )
            logger.info(
                f"Stock restored: Product {instance.Product.Product_id} "
                f"by {instance.Quantity} units (Order detail deleted)"
            )
        except Exception as e:
            logger.error(f"Error restoring stock on order detail delete: {e}")


@receiver(post_save, sender=Return_Order_Details)
def restore_stock_on_return(sender, instance, created, **kwargs):
    """
    Automatically restore product stock when a return order detail is created.
    This ensures returned items are added back to inventory.
    """
    if created and instance.Product:
        try:
            Product.objects.filter(
                Product_id=instance.Product.Product_id
            ).update(
                Quantity_In_Stock=F('Quantity_In_Stock') + instance.Quantity
            )
            logger.info(
                f"Stock restored: Product {instance.Product.Product_id} "
                f"by {instance.Quantity} units (Return order {instance.Return_Order.Return_Order_Id})"
            )
        except Exception as e:
            logger.error(f"Error restoring stock on return: {e}")


@receiver(post_save, sender=Purchase_Details)
def increase_stock_on_purchase(sender, instance, created, **kwargs):
    """
    Automatically increase product stock when a purchase detail is created.
    This ensures inventory is updated when new stock is purchased from suppliers.
    """
    if created and instance.Product:
        try:
            Product.objects.filter(
                Product_id=instance.Product.Product_id
            ).update(
                Quantity_In_Stock=F('Quantity_In_Stock') + instance.Quantity
            )
            logger.info(
                f"Stock increased: Product {instance.Product.Product_id} "
                f"by {instance.Quantity} units (Purchase {instance.Purchase.Purchase_id})"
            )
        except Exception as e:
            logger.error(f"Error increasing stock on purchase: {e}")


@receiver(post_save, sender=Purchase_Return_Details)
def reduce_stock_on_purchase_return(sender, instance, created, **kwargs):
    """
    Automatically reduce product stock when a purchase return detail is created.
    This handles returns to suppliers.
    """
    if created and instance.Product:
        try:
            Product.objects.filter(
                Product_id=instance.Product.Product_id
            ).update(
                Quantity_In_Stock=F('Quantity_In_Stock') - instance.Quantity
            )
            logger.info(
                f"Stock reduced: Product {instance.Product.Product_id} "
                f"by {instance.Quantity} units (Purchase return {instance.Purchase_Return.Purchase_Return_Id})"
            )
        except Exception as e:
            logger.error(f"Error reducing stock on purchase return: {e}")


@receiver(pre_delete, sender=Order)
def handle_order_cancellation(sender, instance, **kwargs):
    """
    Handle stock restoration when an entire order is deleted/cancelled.
    This ensures all order items are returned to stock.
    """
    try:
        order_details = Order_Details.objects.filter(Order=instance).select_related('Product')
        for detail in order_details:
            if detail.Product:
                Product.objects.filter(
                    Product_id=detail.Product.Product_id
                ).update(
                    Quantity_In_Stock=F('Quantity_In_Stock') + detail.Quantity
                )
        logger.info(f"Stock restored for cancelled order {instance.Order_id}")
    except Exception as e:
        logger.error(f"Error handling order cancellation: {e}")


@receiver(post_save, sender=Order)
def update_order_status_on_save(sender, instance, created, **kwargs):
    """
    Log order status changes and trigger any necessary actions.
    """
    if not created:
        # Order was updated, not created
        if instance.Is_Cancel_Order == 1 and instance.Order_Status != 'Cancelled':
            instance.Order_Status = 'Cancelled'
            instance.save(update_fields=['Order_Status'])
            logger.info(f"Order {instance.Order_id} marked as cancelled")


@receiver(post_save, sender=Cart)
def validate_cart_quantity(sender, instance, created, **kwargs):
    """
    Ensure cart quantity doesn't exceed available stock.
    Adjust cart quantity if it exceeds stock.
    """
    if instance.Product:
        available_stock = instance.Product.Quantity_In_Stock or 0
        if instance.Quantity > available_stock:
            # Adjust cart quantity to available stock
            Cart.objects.filter(id=instance.id).update(Quantity=available_stock)
            logger.warning(
                f"Cart quantity adjusted: Product {instance.Product.Product_id} "
                f"from {instance.Quantity} to {available_stock} (stock limit)"
            )


@receiver(post_save, sender=Product)
def log_product_changes(sender, instance, created, **kwargs):
    """
    Log product changes for auditing purposes.
    """
    if created:
        logger.info(
            f"New product created: ID {instance.Product_id}, "
            f"Stock: {instance.Quantity_In_Stock}"
        )
    else:
        logger.info(
            f"Product updated: ID {instance.Product_id}, "
            f"Current stock: {instance.Quantity_In_Stock}"
        )
