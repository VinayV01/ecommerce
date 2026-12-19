from django.db.models import Q

from shop.listing import render_listing
from shop.models import Product


def searchproducts(request):
    query = request.GET.get('q', '').strip()
    products = Product.objects.all()
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(desc__icontains=query) | Q(category__name__icontains=query))
    return render_listing(request, products, query=query,
                          title=f'Results for “{query}”' if query else 'All products')
