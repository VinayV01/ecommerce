"""Order rules shared by the customer pages and the manage pages."""
from django.db import transaction
from django.db.models import F

from cart.models import Cart, Order_details, Payment
from shop.models import Product

O = Order_details
NEXT_STATUSES = {
    O.PENDING: (O.SHIPPED, O.CANCELLED),
    O.SHIPPED: (O.DELIVERED, O.CANCELLED),
}


class Order:
    """All lines that share an order_id, with their payment."""

    def __init__(self, lines, payment):
        first = lines[0]
        self.id, self.date, self.user = first.order_id, first.ordered_date, first.user
        self.address, self.pin, self.phone = first.address, first.pin, first.phone
        self.status, self.status_label = first.delivery_status, first.get_delivery_status_display()
        self.placed = first.payment_status in O.PLACED
        self.cod = first.order_id.startswith('COD')
        self.lines, self.payment = lines, payment
        self.total = payment.amount if payment else None
        self.paid = bool(payment and payment.paid)
        self.can_cancel = self.placed and self.status == O.PENDING
        self.refund_due = self.status == O.CANCELLED and self.paid
        self.next_statuses = [(s, dict(O.DELIVERY_CHOICES)[s]) for s in NEXT_STATUSES.get(self.status, ())]


def load_orders(lines):
    """Group a queryset of order lines into Order objects, newest first."""
    groups = {}
    for line in lines.select_related('product', 'user').order_by('-ordered_date', 'id'):
        groups.setdefault(line.order_id, []).append(line)
    payments = {p.order_id: p for p in Payment.objects.filter(order_id__in=groups)}
    return [Order(group, payments.get(order_id)) for order_id, group in groups.items()]


def take_from_cart(user, lines):
    """Remove ordered units from the cart, keeping anything added since checkout."""
    for line in lines:
        item = Cart.objects.filter(user=user, product_id=line.product_id).first()
        in_cart = item.quantity if item else 0
        if in_cart > line.no_of_items:
            Cart.objects.filter(id=item.id).update(quantity=F('quantity') - line.no_of_items)
        elif item:
            item.delete()
        # Units removed from the cart after checkout went back into stock,
        # but they have now been sold, so take them out again.
        missing = line.no_of_items - in_cart
        if missing > 0:
            Product.objects.filter(id=line.product_id).update(stock=F('stock') - missing)


def complete_payment(user, order, payment_id):
    """Record a verified online payment. Repeated confirmations do nothing."""
    with transaction.atomic():
        updated = Payment.objects.filter(order_id=order.id, paid=False).update(
            paid=True, razorpay_payment_id=payment_id)
        if updated:
            O.objects.filter(order_id=order.id).update(payment_status='completed')
            take_from_cart(user, order.lines)


def change_status(order, new):
    """Move a placed order to a new delivery status. Returns False if not allowed."""
    if not order.placed or new not in NEXT_STATUSES.get(order.status, ()):
        return False
    with transaction.atomic():
        # Matching the old status stops two requests from both restocking.
        updated = O.objects.filter(order_id=order.id, delivery_status=order.status).update(delivery_status=new)
        if not updated:
            return False
        if new == O.CANCELLED:
            for line in order.lines:
                Product.objects.filter(id=line.product_id).update(stock=F('stock') + line.no_of_items)
        if new == O.DELIVERED and order.cod:
            Payment.objects.filter(order_id=order.id).update(paid=True)
            O.objects.filter(order_id=order.id).update(payment_status='completed')
    return True
