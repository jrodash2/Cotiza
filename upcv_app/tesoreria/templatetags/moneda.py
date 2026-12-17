from django import template

register = template.Library()


@register.filter
def q(valor):
    return f'Q {valor:,.2f}'
