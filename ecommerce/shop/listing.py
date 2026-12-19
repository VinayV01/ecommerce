from django.core.paginator import Paginator
from django.shortcuts import render

SORTS = {
    'new': ('Newest', ('-created',)),
    'low': ('Price: low to high', ('price', 'name')),
    'high': ('Price: high to low', ('-price', 'name')),
    'name': ('Name', ('name',)),
}


def positive_int(text):
    text = (text or '').strip()
    return int(text) if text.isascii() and text.isdigit() and len(text) < 10 else None


def render_listing(request, products, **context):
    """Filter, sort and paginate products from the query string."""
    sort = request.GET.get('sort')
    if sort not in SORTS:
        sort = 'new'
    low, high = positive_int(request.GET.get('min')), positive_int(request.GET.get('max'))
    in_stock = request.GET.get('stock') == '1'

    products = products.visible().with_ratings()
    if low is not None:
        products = products.filter(price__gte=low)
    if high is not None:
        products = products.filter(price__lte=high)
    if in_stock:
        products = products.filter(stock__gt=0)

    page = Paginator(products.order_by(*SORTS[sort][1], 'id'), 12).get_page(request.GET.get('page'))
    return render(request, 'products.html', {
        'page': page,
        'sorts': [(key, label) for key, (label, _) in SORTS.items()],
        'sort': sort, 'min': low, 'max': high, 'in_stock': in_stock,
        'filtered': in_stock or low is not None or high is not None,
        **context,
    })
