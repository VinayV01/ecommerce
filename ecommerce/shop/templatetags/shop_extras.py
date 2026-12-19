from django import template

register = template.Library()


@register.filter
def inr(value):
    """Format whole rupees with Indian digit grouping: 150000 -> ₹1,50,000."""
    digits = str(abs(int(value)))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    sign = '-' if int(value) < 0 else ''
    return f"{sign}₹{','.join(groups + [tail])}"


@register.filter
def up_to(value, limit):
    """Numbers 1..min(value, limit), for quantity menus."""
    return range(1, min(value, limit) + 1)
