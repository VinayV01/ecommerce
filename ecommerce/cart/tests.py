import hashlib
import hmac
from unittest.mock import patch

import requests
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from cart.models import Cart, Order_details, Payment
from shop.models import Category, Product

DELIVERY = {'address': '1 MG Road', 'phone': '9876543210', 'pin': '682001', 'method': 'online'}
CREATE_ORDER = 'razorpay.resources.order.Order.create'


@override_settings(RAZORPAY_KEY_ID='id', RAZORPAY_KEY_SECRET='secret')
class CartTests(TestCase):
    def setUp(self):
        cat = Category.objects.create(name='Fruit', desc='d', image='c.png')
        self.pro = Product.objects.create(name='mango', desc='d', image='p.png', price=100, stock=3, category=cat)
        self.user = User.objects.create_user('asha', password='pw')
        self.client.force_login(self.user)

    def post(self, name, arg=None, data=None):
        return self.client.post(reverse(f'cart:{name}', args=[arg or self.pro.id]), data)

    def assertState(self, quantity, stock):
        self.pro.refresh_from_db()
        item = Cart.objects.filter(user=self.user).first()
        self.assertEqual((item.quantity if item else 0, self.pro.stock), (quantity, stock))

    def checkout(self):
        with patch(CREATE_ORDER, return_value={'id': 'order_1'}) as self.create:
            return self.client.post(reverse('cart:orderform'), DELIVERY)

    def sign(self, order='order_1', payment='pay_1'):
        sig = hmac.new(b'secret', f'{order}|{payment}'.encode(), hashlib.sha256).hexdigest()
        return {'razorpay_payment_id': payment, 'razorpay_signature': sig}

    def test_quantities_and_stock_stay_in_step(self):
        for _ in range(5):
            self.post('addtocart')
        self.assertState(3, 0)
        self.post('cart_remove')
        self.assertState(2, 1)
        self.assertContains(self.client.get(reverse('cart:cartview')), '₹200')
        self.post('cart_fullremove')
        self.assertState(0, 3)
        self.post('addtocart')
        self.post('cart_remove')
        self.assertState(0, 3)

    def test_get_does_not_change_cart(self):
        self.client.get(reverse('cart:addtocart', args=[self.pro.id]))
        self.assertState(0, 3)

    def test_login_required(self):
        self.client.logout()
        for name in ('cartview', 'orderform', 'orderview'):
            self.assertEqual(self.client.get(reverse(f'cart:{name}')).status_code, 302)
        self.assertEqual(self.post('addtocart').status_code, 302)

    def test_full_purchase(self):
        self.post('addtocart')
        self.post('addtocart')
        self.assertRedirects(self.checkout(), reverse('cart:payment', args=['order_1']))
        self.assertEqual(self.create.call_args.args[0]['amount'], 20000)
        self.post('addtocart')  # added after checkout, so it must survive payment
        for _ in range(2):  # a repeated confirmation must change nothing
            response = self.client.post(reverse('cart:status', args=['order_1']), self.sign(), follow=True)
            self.assertContains(response, 'We have received your payment')
            self.assertState(1, 0)
        self.assertContains(self.client.get(reverse('cart:orderview')), 'order_1')

    def test_paying_after_emptying_cart_still_takes_stock(self):
        self.post('addtocart')
        self.checkout()
        self.post('cart_fullremove')
        self.post('status', 'order_1', self.sign())
        self.assertState(0, 2)

    def test_bad_signature_is_not_a_payment(self):
        self.post('addtocart')
        self.checkout()
        forged = {'razorpay_payment_id': 'pay_1', 'razorpay_signature': 'forged'}
        for data in (forged, {}, self.sign(order='order_2')):
            with self.assertLogs('cart.views', 'WARNING'):
                response = self.client.post(reverse('cart:status', args=['order_1']), data, follow=True)
            self.assertContains(response, 'Payment not confirmed')
        self.assertFalse(Payment.objects.get().paid)
        self.assertState(1, 2)

    def test_other_users_cannot_open_an_order(self):
        self.post('addtocart')
        self.checkout()
        self.client.force_login(User.objects.create_user('eve'))
        for name in ('payment', 'status'):
            self.assertEqual(self.client.get(reverse(f'cart:{name}', args=['order_1'])).status_code, 404)

    def test_checkout_errors(self):
        self.assertRedirects(self.client.get(reverse('cart:orderform')), reverse('cart:cartview'))
        self.post('addtocart')
        response = self.client.post(reverse('cart:orderform'), {**DELIVERY, 'phone': '12'})
        self.assertContains(response, '10-digit')
        with patch(CREATE_ORDER, side_effect=requests.ConnectionError), self.assertLogs('cart.views', 'ERROR'):
            response = self.client.post(reverse('cart:orderform'), DELIVERY)
        self.assertContains(response, 'could not reach the payment service')
        self.assertFalse(Order_details.objects.exists())

    def cod_order(self, quantity=2):
        self.post('addtocart', data={'quantity': quantity})
        self.client.post(reverse('cart:orderform'), {**DELIVERY, 'method': 'cod'})
        return Order_details.objects.latest('id').order_id

    def set_status(self, order_id, status):
        self.client.force_login(User.objects.get_or_create(username='boss', is_superuser=True)[0])
        self.client.post(reverse('shop:manage_order', args=[order_id]), {'status': status})
        self.client.force_login(self.user)
        return Order_details.objects.filter(order_id=order_id).first().delivery_status

    def test_quantity_cannot_exceed_stock(self):
        self.post('addtocart', data={'quantity': 4})
        self.assertState(0, 3)
        self.post('addtocart', data={'quantity': 3})
        self.assertState(3, 0)

    def test_hidden_product_cannot_be_bought(self):
        Product.objects.update(available=False)
        self.post('addtocart')
        self.assertState(0, 3)

    def test_cash_on_delivery(self):
        order_id = self.cod_order()
        self.assertState(0, 1)
        self.assertContains(self.client.get(reverse('cart:status', args=[order_id])), 'pay on delivery')
        self.assertContains(self.client.get(reverse('cart:orderview')), 'Mango')
        self.assertEqual(Order_details.objects.get().price, 100)
        self.assertContains(self.client.get(reverse('cart:order', args=[order_id])), '₹200')
        self.assertFalse(Payment.objects.get().paid)
        self.assertEqual(self.set_status(order_id, 'delivered'), 'pending')  # cannot skip shipping
        self.assertEqual(self.set_status(order_id, 'shipped'), 'shipped')
        self.assertEqual(self.set_status(order_id, 'delivered'), 'delivered')
        self.assertTrue(Payment.objects.get().paid)

    @override_settings(COD_ENABLED=False)
    def test_cash_on_delivery_can_be_turned_off(self):
        self.post('addtocart')
        self.client.post(reverse('cart:orderform'), {**DELIVERY, 'method': 'cod'})
        self.assertFalse(Order_details.objects.exists())

    def test_cancel_returns_stock_once(self):
        order_id = self.cod_order()
        for _ in range(2):
            self.post('cancel', order_id)
            self.assertState(0, 3)
        self.assertEqual(self.set_status(order_id, 'shipped'), 'cancelled')

    def test_customer_cannot_cancel_after_shipping(self):
        order_id = self.cod_order()
        self.set_status(order_id, 'shipped')
        self.post('cancel', order_id)
        self.assertState(0, 1)

    def test_cancelled_paid_order_is_flagged_for_refund(self):
        self.post('addtocart')
        self.checkout()
        self.post('status', 'order_1', self.sign())
        self.assertContains(self.client.post(reverse('cart:cancel', args=['order_1']), follow=True), 'will refund you')
        self.client.force_login(User.objects.create_superuser('boss'))
        self.assertContains(self.client.get(reverse('shop:manage_order', args=['order_1'])), 'Refund payment pay_1')
        self.assertEqual(self.client.get(reverse('shop:manage')).context['refunds'], 1)

    def test_delivery_details_are_remembered(self):
        self.cod_order(1)
        self.post('addtocart')
        self.assertContains(self.client.get(reverse('cart:orderform')), '1 MG Road')

    def test_other_users_cannot_cancel(self):
        order_id = self.cod_order()
        self.client.force_login(User.objects.create_user('eve'))
        self.assertEqual(self.post('cancel', order_id).status_code, 404)
