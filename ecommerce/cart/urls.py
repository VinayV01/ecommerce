from django.urls import path

from cart import views

app_name = 'cart'

urlpatterns = [
    path('<int:i>', views.addtocart, name='addtocart'),
    path('cartview', views.cart_view, name='cartview'),
    path('cart_remove/<int:i>', views.cart_remove, name='cart_remove'),
    path('cart_fullremove/<int:i>', views.cart_fullremove, name='cart_fullremove'),
    path('orderform', views.orderform, name='orderform'),
    path('payment/<str:order_id>', views.payment, name='payment'),
    path('payment-status/<str:order_id>', views.payment_status, name='status'),
    path('orderview', views.orderview, name='orderview'),
    path('order/<str:order_id>', views.order_detail, name='order'),
    path('order/<str:order_id>/cancel', views.order_cancel, name='cancel'),
]
