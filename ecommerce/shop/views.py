from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView, PasswordResetConfirmView
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from cart.models import Order_details
from shop.forms import ContactForm, ProfileForm, RegisterForm, ReviewForm, UserForm
from shop.listing import render_listing
from shop.models import Category, Product, Profile, Review, Subscriber, Wish


def back_or(request, default):
    """Redirect to the posted `next` page if it is on this site."""
    back = request.POST.get('next', '')
    if url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(back)
    return redirect(default)


def categories(request):
    return render(request, 'categories.html', {
        'latest': Product.objects.visible().with_ratings().order_by('-created')[:8],
    })


def all_products(request):
    return render_listing(request, Product.objects.all(), title='All products')


def products(request, i):
    category = get_object_or_404(Category, id=i)
    return render_listing(request, Product.objects.filter(category=category), cat=category, title=category.name)


def can_review(user, product):
    """Only customers who received the product may review it."""
    return user.is_authenticated and Order_details.objects.filter(
        user=user, product=product, delivery_status=Order_details.DELIVERED,
        payment_status__in=Order_details.PLACED).exists()


def render_detail(request, product, form=None):
    reviews = product.reviews.select_related('user')
    if form is None and can_review(request.user, product):
        form = ReviewForm(instance=reviews.filter(user=request.user).first())
    related = (Product.objects.visible().with_ratings()
               .filter(category=product.category).exclude(id=product.id).order_by('-created')[:4])
    return render(request, 'detail.html', {
        'pro': product, 'related': related, 'reviews': reviews, 'form': form})


def get_product(i):
    return get_object_or_404(Product.objects.with_ratings().select_related('category'), id=i)


def productdetail(request, i):
    return render_detail(request, get_product(i))


@login_required
def review(request, i):
    product = get_product(i)
    if request.method != 'POST' or not can_review(request.user, product):
        return redirect('shop:detail', i)
    form = ReviewForm(request.POST, instance=Review.objects.filter(user=request.user, product=product).first()
                      or Review(user=request.user, product=product))
    if not form.is_valid():
        return render_detail(request, product, form)
    form.save()
    messages.success(request, 'Thanks, your review is posted.')
    return redirect('shop:detail', i)


@login_required
def wishlist(request):
    pro = Product.objects.with_ratings().filter(wish__user=request.user).order_by('-wish__added')
    return render(request, 'wishlist.html', {'pro': pro})


@login_required
def wish_toggle(request, i):
    if request.method != 'POST':
        return redirect('shop:detail', i)
    product = get_object_or_404(Product, id=i)
    wish, created = Wish.objects.get_or_create(user=request.user, product=product)
    if not created:
        wish.delete()
    return back_or(request, 'shop:wishlist')


def register(request):
    if request.user.is_authenticated:
        return redirect('shop:categories')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f'Welcome, {user.first_name}. Your account is ready.')
        return redirect('shop:categories')
    return render(request, 'register.html', {'form': form, 'title': 'Create an account', 'button': 'Create account'})


user_login = LoginView.as_view(
    template_name='login.html', redirect_authenticated_user=True,
    extra_context={'title': 'Log in', 'button': 'Log in'})


@require_POST
def user_logout(request):
    logout(request)
    messages.success(request, 'You are logged out.')
    return redirect('shop:login')


@login_required
def account(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    user_form = UserForm(request.POST or None, instance=request.user)
    profile_form = ProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and user_form.is_valid() and profile_form.is_valid():
        user_form.save()
        profile_form.save()
        messages.success(request, 'Your details are saved.')
        return redirect('shop:account')
    return render(request, 'account.html', {'user_form': user_form, 'profile_form': profile_form})


@login_required
def change_password(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        update_session_auth_hash(request, form.save())
        messages.success(request, 'Your password is changed.')
        return redirect('shop:account')
    return render(request, 'form_page.html', {
        'form': form, 'title': 'Change password', 'button': 'Change password', 'cancel': reverse_lazy('shop:account')})


class ResetConfirmView(PasswordResetConfirmView):
    template_name = 'reset_confirm.html'
    success_url = reverse_lazy('shop:login')

    def form_valid(self, form):
        messages.success(self.request, 'Your password is changed. Log in with the new one.')
        return super().form_valid(form)


@require_POST
def subscribe(request):
    email = request.POST.get('email', '').strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        messages.error(request, 'Enter a valid email address to subscribe.')
    else:
        Subscriber.objects.get_or_create(email=email)
        messages.success(request, 'You are on the list. We will email you shop news.')
    return back_or(request, 'shop:categories')


def contact(request):
    initial = {}
    if request.user.is_authenticated:
        initial = {'name': request.user.get_full_name(), 'email': request.user.email}
    form = ContactForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your message is sent. We will reply by email.')
        return redirect('shop:contact')
    return render(request, 'form_page.html', {
        'form': form, 'title': 'Contact us', 'button': 'Send message',
        'intro': 'For help with an order, include its order number.'})
