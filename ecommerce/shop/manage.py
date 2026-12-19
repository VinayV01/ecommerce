"""Shop management pages, for superusers only."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from cart.models import Order_details, Payment
from cart.orders import change_status, load_orders
from shop.forms import CategoryForm, ProductForm, StockForm
from shop.models import Category, ContactMessage, Product

LOW_STOCK = 5


def superuser_required(view):
    """Send visitors to login; refuse logged-in users who are not superusers."""
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def placed_lines():
    return Order_details.objects.filter(payment_status__in=Order_details.PLACED)


@superuser_required
def dashboard(request):
    cancelled = Order_details.objects.filter(delivery_status=Order_details.CANCELLED).values('order_id')
    paid = Payment.objects.filter(paid=True)
    return render(request, 'manage/dashboard.html', {
        'sales': paid.exclude(order_id__in=cancelled).aggregate(n=Sum('amount'))['n'] or 0,
        'to_ship': placed_lines().filter(delivery_status=Order_details.PENDING)
                                 .values('order_id').distinct().count(),
        'refunds': paid.filter(order_id__in=cancelled).count(),
        'unread': ContactMessage.objects.filter(handled=False).count(),
        'low_stock': Product.objects.visible().filter(stock__lte=LOW_STOCK).order_by('stock', 'name'),
        'orders': load_orders(placed_lines())[:6],
    })


@superuser_required
def orders(request):
    status = request.GET.get('status', '')
    lines = placed_lines()
    if status in dict(Order_details.DELIVERY_CHOICES):
        lines = lines.filter(delivery_status=status)
    return render(request, 'manage/orders.html', {
        'page': Paginator(load_orders(lines), 20).get_page(request.GET.get('page')),
        'status': status, 'statuses': Order_details.DELIVERY_CHOICES})


@superuser_required
def order(request, order_id):
    found = load_orders(placed_lines().filter(order_id=order_id))
    if not found:
        raise Http404
    if request.method == 'POST':
        if change_status(found[0], request.POST.get('status')):
            messages.success(request, 'Order updated.')
        else:
            messages.error(request, 'That change is not possible for this order.')
        return redirect('shop:manage_order', order_id)
    return render(request, 'manage/order.html', {'order': found[0]})


@superuser_required
def products(request):
    query = request.GET.get('find', '').strip()
    found = Product.objects.select_related('category').order_by('name')
    if query:
        found = found.filter(Q(name__icontains=query) | Q(category__name__icontains=query))
    return render(request, 'manage/products.html', {
        'page': Paginator(found, 20).get_page(request.GET.get('page')), 'find': query})


@superuser_required
def categories(request):
    return render(request, 'manage/categories.html', {
        'categories': Category.objects.annotate(n=Count('product')).order_by('name')})


def edit(request, form_class, title, done, instance=None):
    """Show a create or edit form and return to `done` after saving."""
    form = form_class(request.POST or None, request.FILES or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        saved = form.save()
        messages.success(request, f'“{saved.name}” saved.')
        return redirect(done)
    return render(request, 'form_page.html', {
        'form': form, 'title': title, 'button': 'Save', 'upload': True, 'cancel': reverse(done)})


@superuser_required
def addcategories(request):
    return edit(request, CategoryForm, 'Add category', 'shop:manage_categories')


@superuser_required
def category_edit(request, i):
    return edit(request, CategoryForm, 'Edit category', 'shop:manage_categories', get_object_or_404(Category, id=i))


@superuser_required
def category_delete(request, i):
    category = get_object_or_404(Category, id=i)
    if request.method == 'POST':
        # Deleting a category would delete its products too, so only allow empty ones.
        if category.product_set.exists():
            messages.error(request, 'Move or remove the products in this category first.')
        else:
            category.delete()
            messages.success(request, 'Category deleted.')
    return redirect('shop:manage_categories')


@superuser_required
def addproducts(request):
    return edit(request, ProductForm, 'Add product', 'shop:manage_products')


@superuser_required
def product_edit(request, i):
    return edit(request, ProductForm, 'Edit product', 'shop:manage_products', get_object_or_404(Product, id=i))


@superuser_required
def addstock(request, i):
    return edit(request, StockForm, 'Update stock', 'shop:manage_products', get_object_or_404(Product, id=i))


@superuser_required
def contact_messages(request):
    if request.method == 'POST':
        message = get_object_or_404(ContactMessage, id=request.POST.get('id') or 0)
        message.handled = not message.handled
        message.save()
        return redirect('shop:manage_messages')
    return render(request, 'manage/messages.html', {
        'page': Paginator(ContactMessage.objects.all(), 20).get_page(request.GET.get('page'))})
