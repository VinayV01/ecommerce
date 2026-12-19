import logging
import secrets

import razorpay
import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from cart.forms import CheckoutForm
from cart.models import Cart, Order_details, Payment
from cart.orders import change_status, complete_payment, load_orders, take_from_cart
from shop.listing import positive_int
from shop.models import Product, Profile

logger = logging.getLogger(__name__)


def razorpay_client():
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def cart_items(user):
    return Cart.objects.filter(user=user, quantity__gt=0).select_related('product').order_by('date_added')


def cart_total(items):
    return sum(item.subtotal() for item in items)


# Stock is reserved when an item enters the cart and returned when it leaves,
# so every cart change updates Product.stock in the same transaction.

@login_required
def addtocart(request, i):
    if request.method != 'POST':
        return redirect('shop:detail', i)
    product = get_object_or_404(Product, id=i)
    quantity = positive_int(request.POST.get('quantity')) or 1
    with transaction.atomic():
        reserved = Product.objects.filter(id=i, available=True, stock__gte=quantity).update(
            stock=F('stock') - quantity)
        if reserved:
            item = Cart.objects.filter(user=request.user, product=product).first()
            if item:
                Cart.objects.filter(id=item.id).update(quantity=F('quantity') + quantity)
            else:
                Cart.objects.create(user=request.user, product=product, quantity=quantity)
    if not reserved:
        left = product.stock if product.in_stock else 0
        messages.error(request, f'Only {left} more available.' if left else f'No more “{product.name}” in stock.')
        if quantity > 1:
            return redirect('shop:detail', i)
    return redirect('cart:cartview')


@login_required
def cart_view(request):
    items = list(cart_items(request.user))
    return render(request, 'cart.html', {'cart': items, 'total': cart_total(items)})


@login_required
def cart_remove(request, i):
    if request.method == 'POST':
        with transaction.atomic():
            item = cart_items(request.user).filter(product_id=i).first()
            if item:
                if item.quantity > 1:
                    Cart.objects.filter(id=item.id).update(quantity=F('quantity') - 1)
                else:
                    item.delete()
                Product.objects.filter(id=i).update(stock=F('stock') + 1)
    return redirect('cart:cartview')


@login_required
def cart_fullremove(request, i):
    if request.method == 'POST':
        with transaction.atomic():
            for item in cart_items(request.user).filter(product_id=i):
                Product.objects.filter(id=i).update(stock=F('stock') + item.quantity)
                item.delete()
    return redirect('cart:cartview')


@login_required
def orderform(request):
    items = list(cart_items(request.user))
    if not items:
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cartview')

    total = cart_total(items)
    profile, _ = Profile.objects.get_or_create(user=request.user)
    form = CheckoutForm(request.POST or None, initial={
        'address': profile.address, 'phone': profile.phone, 'pin': profile.pin})
    if request.method == 'POST' and form.is_valid():
        cod = form.cleaned_data['method'] == 'cod'
        order_id = 'COD' + secrets.token_hex(6).upper() if cod else create_razorpay_order(total)
        if order_id:
            save_order(request.user, items, total, order_id, form.cleaned_data, profile, cod)
            return redirect('cart:status' if cod else 'cart:payment', order_id)
        form.add_error(None, 'We could not reach the payment service. You have not been charged. Please try again.')

    return render(request, 'orderform.html', {'form': form, 'cart': items, 'total': total})


def create_razorpay_order(total):
    """Return the new Razorpay order id, or None if the service fails."""
    try:
        return razorpay_client().order.create({'amount': total * 100, 'currency': 'INR'})['id']
    except (razorpay.errors.BadRequestError, razorpay.errors.GatewayError,
            razorpay.errors.ServerError, requests.RequestException):
        logger.exception('Could not create a Razorpay order')


@transaction.atomic
def save_order(user, items, total, order_id, delivery, profile, cod):
    details = {key: delivery[key] for key in ('address', 'phone', 'pin')}
    for key, value in details.items():
        setattr(profile, key, value)
    profile.save()
    Payment.objects.create(name=user.username[:30], amount=total, order_id=order_id)
    lines = Order_details.objects.bulk_create([
        Order_details(product=item.product, user=user, no_of_items=item.quantity, price=item.product.price,
                      order_id=order_id, payment_status='cod' if cod else 'pending', **details)
        for item in items
    ])
    if cod:
        take_from_cart(user, lines)


def get_user_order(user, order_id):
    """Return one of this user's orders, or 404."""
    orders = load_orders(Order_details.objects.filter(user=user, order_id=order_id))
    if not orders:
        raise Http404
    return orders[0]


@login_required
def payment(request, order_id):
    order = get_user_order(request.user, order_id)
    if order.placed or not order.payment:
        return redirect('cart:status', order_id)
    return render(request, 'payment.html', {
        'order': order,
        'checkout': {
            'key': settings.RAZORPAY_KEY_ID,
            'amount': order.total * 100,
            'currency': 'INR',
            'order_id': order_id,
            'name': 'My Shop',
            'prefill': {
                'name': request.user.get_full_name() or request.user.username,
                'email': request.user.email,
                'contact': f'+91{order.phone}',
            },
            'theme': {'color': '#ff084e'},
        },
    })


@login_required
def payment_status(request, order_id):
    order = get_user_order(request.user, order_id)

    if request.method == 'POST':
        payment_id = request.POST.get('razorpay_payment_id', '')
        try:
            # The order id comes from the URL, whose owner was checked above,
            # so a signature for some other order cannot be replayed here.
            razorpay_client().utility.verify_payment_signature({
                'razorpay_order_id': order_id,
                'razorpay_payment_id': payment_id,
                'razorpay_signature': request.POST.get('razorpay_signature', ''),
            })
        except razorpay.errors.SignatureVerificationError:
            logger.warning('Payment signature check failed for order %s', order_id)
        else:
            complete_payment(request.user, order, payment_id)
        return redirect('cart:status', order_id)

    return render(request, 'payment-status.html', {'order': order})


@login_required
def orderview(request):
    lines = Order_details.objects.filter(user=request.user, payment_status__in=Order_details.PLACED)
    return render(request, 'orderview.html', {'orders': load_orders(lines)})


@login_required
def order_detail(request, order_id):
    order = get_user_order(request.user, order_id)
    if not order.placed:
        return redirect('cart:payment', order_id)
    return render(request, 'order.html', {'order': order})


@login_required
def order_cancel(request, order_id):
    order = get_user_order(request.user, order_id)
    if request.method == 'POST':
        if order.can_cancel and change_status(order, Order_details.CANCELLED):
            messages.success(request, 'Your order is cancelled.')
        else:
            messages.error(request, 'This order can no longer be cancelled.')
    return redirect('cart:order', order_id)
