from django.db import models

# Create your models here.
from shop.models import Product
from django.contrib.auth.models import User

class Cart(models.Model):
    product=models.ForeignKey(Product,on_delete=models.CASCADE)
    user=models.ForeignKey(User,on_delete=models.CASCADE)
    quantity=models.IntegerField()
    date_added=models.DateTimeField(auto_now_add=True)

    def subtotal(self):
        return self.product.price*self.quantity

    def __str__(self):
        return self.product.name

class Order_details(models.Model):
    """One product line of an order. Lines of the same order share order_id."""
    PENDING, SHIPPED, DELIVERED, CANCELLED = 'pending', 'shipped', 'delivered', 'cancelled'
    DELIVERY_CHOICES = [
        (PENDING, 'Preparing'), (SHIPPED, 'Shipped'), (DELIVERED, 'Delivered'), (CANCELLED, 'Cancelled'),
    ]
    # An order counts as placed once it is paid online or confirmed as cash on delivery.
    PLACED = ('completed', 'cod')

    # PROTECT: deleting a product must not erase order history.
    product=models.ForeignKey(Product,on_delete=models.PROTECT)
    user=models.ForeignKey(User,on_delete=models.CASCADE)
    no_of_items=models.IntegerField()
    # Unit price when ordered; empty on orders made before this was recorded.
    price=models.IntegerField(null=True,blank=True)
    address=models.TextField()
    phone=models.BigIntegerField()
    pin=models.IntegerField()

    order_id=models.CharField(max_length=30)
    payment_status=models.CharField(max_length=30,default="pending")
    delivery_status=models.CharField(max_length=30,default=PENDING,choices=DELIVERY_CHOICES)
    ordered_date=models.DateTimeField(auto_now_add=True)

    @property
    def quantity(self):
        return self.no_of_items

    def subtotal(self):
        return None if self.price is None else self.price*self.no_of_items

    def __str__(self):
        return self.order_id

class Payment(models.Model):
    name=models.CharField(max_length=30)
    amount=models.IntegerField()
    order_id=models.CharField(max_length=30)
    razorpay_payment_id=models.CharField(max_length=30,blank=True)
    paid=models.BooleanField(default=False)

    def __str__(self):
        return self.order_id

