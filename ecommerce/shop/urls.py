from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView

from shop import manage, views

app_name = 'shop'


def page(name):
    return TemplateView.as_view(template_name=f'pages/{name}.html')


urlpatterns = [
    path('', views.categories, name='categories'),
    path('shop', views.all_products, name='all'),
    path('products/<int:i>', views.products, name='products'),
    path('detail/<int:i>', views.productdetail, name='detail'),
    path('detail/<int:i>/review', views.review, name='review'),
    path('wishlist', views.wishlist, name='wishlist'),
    path('wishlist/<int:i>', views.wish_toggle, name='wish'),

    path('register', views.register, name='register'),
    path('login', views.user_login, name='login'),
    path('logout', views.user_logout, name='logout'),
    path('account', views.account, name='account'),
    path('account/password', views.change_password, name='password'),
    path('password-reset', auth.PasswordResetView.as_view(
        template_name='form_page.html',
        email_template_name='email/password_reset.txt',
        subject_template_name='email/password_reset_subject.txt',
        success_url=reverse_lazy('shop:password_reset_done'),
        extra_context={'title': 'Reset your password', 'button': 'Email me a link',
                       'intro': 'Enter the email address on your account and we will send you a reset link.'},
    ), name='password_reset'),
    path('password-reset/sent', page('reset_sent'), name='password_reset_done'),
    path('password-reset/<uidb64>/<token>', views.ResetConfirmView.as_view(), name='password_reset_confirm'),

    path('about', page('about'), name='about'),
    path('faq', page('faq'), name='faq'),
    path('shipping-returns', page('shipping'), name='shipping'),
    path('privacy', page('privacy'), name='privacy'),
    path('subscribe', views.subscribe, name='subscribe'),
    path('contact', views.contact, name='contact'),

    path('manage/', manage.dashboard, name='manage'),
    path('manage/orders', manage.orders, name='manage_orders'),
    path('manage/orders/<str:order_id>', manage.order, name='manage_order'),
    path('manage/products', manage.products, name='manage_products'),
    path('manage/products/<int:i>', manage.product_edit, name='product_edit'),
    path('manage/categories', manage.categories, name='manage_categories'),
    path('manage/categories/<int:i>', manage.category_edit, name='category_edit'),
    path('manage/categories/<int:i>/delete', manage.category_delete, name='category_delete'),
    path('manage/messages', manage.contact_messages, name='manage_messages'),
    path('addcategories', manage.addcategories, name='addcategories'),
    path('addproducts', manage.addproducts, name='addproducts'),
    path('addstock/<int:i>', manage.addstock, name='addstock'),
]
