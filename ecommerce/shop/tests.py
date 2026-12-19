import tempfile
from io import BytesIO

from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from cart.models import Order_details
from shop.models import Category, ContactMessage, Product, Review, Subscriber, Wish
from shop.templatetags.shop_extras import inr


def png():
    buf = BytesIO()
    Image.new('RGB', (4, 4)).save(buf, 'PNG')
    return SimpleUploadedFile('x.png', buf.getvalue(), 'image/png')


class ShopTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Fruit', desc='d', image='c.png')
        self.pro = Product.objects.create(
            name='mango', desc='d', image='p.png', price=150000, stock=3, category=self.cat)
        User.objects.create_user('asha', password='pw')
        User.objects.create_superuser('boss', password='pw')

    def test_public_pages(self):
        for url in (reverse('shop:categories'), reverse('shop:products', args=[self.cat.id]),
                    reverse('shop:detail', args=[self.pro.id])):
            self.assertContains(self.client.get(url), '₹1,50,000')
        self.assertEqual(self.client.get(reverse('shop:detail', args=[999])).status_code, 404)

    def test_inr(self):
        self.assertEqual([inr(n) for n in (0, 50, 1000, 12345678)], ['₹0', '₹50', '₹1,000', '₹1,23,45,678'])

    def test_search(self):
        url = reverse('search:search')
        self.assertContains(self.client.get(url, {'q': 'MANG'}), 'Mango')
        self.assertContains(self.client.get(url, {'q': 'zzz'}), 'No products match')
        self.assertContains(self.client.get(url), 'All products')

    def test_register(self):
        data = {'username': 'ravi', 'first_name': 'Ravi', 'email': 'r@example.com',
                'password1': 'long-Pass-91', 'password2': 'different'}
        url = reverse('shop:register')
        self.assertContains(self.client.post(url, data), 'class="errors"')
        data['password2'] = data['password1']
        self.assertRedirects(self.client.post(url, data), reverse('shop:categories'))
        self.client.logout()
        self.assertContains(self.client.post(url, data), 'already exists')

    def test_login_returns_to_product_and_logout(self):
        detail = reverse('shop:detail', args=[self.pro.id])
        url = reverse('shop:login')
        self.assertContains(self.client.post(url, {'username': 'asha', 'password': 'no'}), 'form-error')
        self.assertRedirects(self.client.post(url, {'username': 'asha', 'password': 'pw', 'next': detail}), detail)
        self.assertRedirects(self.client.post(reverse('shop:logout')), url)

    def test_admin_pages_are_protected(self):
        urls = [reverse(f'shop:{name}') for name in (
            'manage', 'manage_orders', 'manage_products', 'manage_categories', 'manage_messages',
            'addcategories', 'addproducts')]
        urls += [reverse('shop:addstock', args=[self.pro.id]), reverse('shop:product_edit', args=[self.pro.id]),
                 reverse('shop:category_edit', args=[self.cat.id])]
        for username, expected in ((None, 302), ('asha', 403), ('boss', 200)):
            if username:
                self.client.login(username=username, password='pw')
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, expected)

    def test_admin_adds_category_product_and_stock(self):
        self.client.login(username='boss', password='pw')
        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            self.client.post(reverse('shop:addcategories'), {'name': 'Books', 'desc': 'd', 'image': png()})
            cat = Category.objects.get(name='Books')
            self.client.post(reverse('shop:addproducts'), {
                'name': 'Atlas', 'desc': 'd', 'image': png(), 'price': 10, 'stock': 2, 'category': cat.id,
                'available': 'on'})
            product = Product.objects.get(name='Atlas')
        self.assertEqual(product.category, cat)
        url = reverse('shop:addstock', args=[product.id])
        self.client.post(url, {'stock': 9})
        product.refresh_from_db()
        self.assertEqual(product.stock, 9)
        self.assertContains(self.client.post(url, {'stock': -1}), 'class="errors"')

    def names(self, **params):
        page = self.client.get(reverse('shop:all'), params).context['page']
        return [product.name for product in page]

    def test_listing_filters_and_sorting(self):
        Product.objects.create(name='fig', desc='d', image='p.png', price=50, stock=0, category=self.cat)
        Product.objects.create(name='old', desc='d', image='p.png', price=70, stock=1, category=self.cat, available=False)
        self.assertEqual(self.names(sort='low'), ['fig', 'mango'])
        self.assertEqual(self.names(sort='high'), ['mango', 'fig'])
        self.assertEqual(self.names(stock='1'), ['mango'])
        self.assertEqual(self.names(max='60'), ['fig'])
        self.assertEqual(self.names(min='60'), ['mango'])
        self.assertEqual(len(self.names(min='x', max='²', sort='nope', page='99')), 2)

    def test_pagination_keeps_filters(self):
        for n in range(13):
            Product.objects.create(name=f'p{n}', desc='d', image='p.png', price=5, stock=1, category=self.cat)
        response = self.client.get(reverse('shop:all'), {'max': '9'})
        self.assertContains(response, '?max=9&amp;page=2')

    def test_info_pages(self):
        for name in ('about', 'faq', 'shipping', 'privacy', 'contact', 'password_reset', 'password_reset_done'):
            self.assertEqual(self.client.get(reverse(f'shop:{name}')).status_code, 200)

    def test_wishlist(self):
        url = reverse('shop:wish', args=[self.pro.id])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(Wish.objects.exists())
        self.client.login(username='asha', password='pw')
        self.assertRedirects(self.client.post(url, {'next': 'https://evil.example/'}), reverse('shop:wishlist'))
        self.assertContains(self.client.get(reverse('shop:wishlist')), 'Mango')
        self.client.post(url)
        self.assertFalse(Wish.objects.exists())

    def test_only_customers_with_delivery_can_review(self):
        self.client.login(username='asha', password='pw')
        url = reverse('shop:review', args=[self.pro.id])
        self.client.post(url, {'rating': 5})
        self.assertFalse(Review.objects.exists())
        Order_details.objects.create(
            product=self.pro, user=User.objects.get(username='asha'), no_of_items=1, address='a', phone=1, pin=1,
            order_id='o', payment_status='completed', delivery_status='delivered')
        self.assertContains(self.client.post(url, {'rating': 9}), 'class="errors"')
        self.client.post(url, {'rating': 5, 'text': 'Sweet'})
        self.client.post(url, {'rating': 4, 'text': 'Still sweet'})
        self.assertEqual(Review.objects.get().rating, 4)
        self.assertContains(self.client.get(reverse('shop:detail', args=[self.pro.id])), 'Still sweet')

    def test_account_and_password(self):
        self.client.login(username='asha', password='pw')
        data = {'first_name': 'Asha', 'last_name': '', 'email': 'a@example.com', 'address': 'x', 'phone': '12', 'pin': ''}
        url = reverse('shop:account')
        self.assertContains(self.client.post(url, data), '10-digit')
        data['phone'] = '9876543210'
        self.assertRedirects(self.client.post(url, data), url)
        self.assertEqual(User.objects.get(username='asha').profile.phone, '9876543210')
        self.assertRedirects(self.client.post(reverse('shop:password'), {
            'old_password': 'pw', 'new_password1': 'long-Pass-91', 'new_password2': 'long-Pass-91'}), url)

    def test_password_reset_by_email(self):
        User.objects.filter(username='asha').update(email='a@example.com')
        self.client.post(reverse('shop:password_reset'), {'email': 'a@example.com'})
        link = next(line for line in mail.outbox[0].body.splitlines() if line.startswith('http'))
        response = self.client.get(link, follow=True)
        new = {'new_password1': 'long-Pass-91', 'new_password2': 'long-Pass-91'}
        self.assertRedirects(self.client.post(response.request['PATH_INFO'], new), reverse('shop:login'))
        self.assertTrue(self.client.login(username='asha', password='long-Pass-91'))
        self.assertContains(self.client.get(link, follow=True), 'expired')

    def test_contact_message_reaches_admin(self):
        self.client.post(reverse('shop:contact'), {'name': 'Ravi', 'email': 'r@example.com', 'message': 'Hi <b>'})
        self.client.login(username='boss', password='pw')
        url = reverse('shop:manage_messages')
        self.assertContains(self.client.get(url), 'Hi &lt;b&gt;')
        self.client.post(url, {'id': ContactMessage.objects.get().id})
        self.assertTrue(ContactMessage.objects.get().handled)

    def test_only_empty_categories_can_be_deleted(self):
        self.client.login(username='boss', password='pw')
        url = reverse('shop:category_delete', args=[self.cat.id])
        self.client.post(url)
        self.assertTrue(Category.objects.exists())
        self.pro.delete()
        self.client.post(url)
        self.assertFalse(Category.objects.exists())

    def test_subscribe(self):
        url = reverse('shop:subscribe')
        self.client.post(url, {'email': 'nope'})
        self.assertFalse(Subscriber.objects.exists())
        for email in ('a@example.com', 'A@example.com '):
            self.assertRedirects(self.client.post(url, {'email': email, 'next': reverse('shop:faq')}), reverse('shop:faq'))
        self.assertEqual(Subscriber.objects.get().email, 'a@example.com')
