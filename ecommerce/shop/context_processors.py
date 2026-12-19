from django.conf import settings

from shop.models import Category, Wish


def links(request):
    wishes = set()
    if request.user.is_authenticated:
        wishes = set(Wish.objects.filter(user=request.user).values_list('product_id', flat=True))
    return {'links': Category.objects.all(), 'wish_ids': wishes, 'cod_enabled': settings.COD_ENABLED}
