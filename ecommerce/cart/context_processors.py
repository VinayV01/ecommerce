from django.db.models import Sum

from cart.models import Cart


def count_items(request):
    count = 0
    if request.user.is_authenticated:
        count = Cart.objects.filter(user=request.user).aggregate(n=Sum('quantity'))['n'] or 0
    return {'count': count}
