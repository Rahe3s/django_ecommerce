from django.conf import settings


def currency(request):
    """Make the shop's currency symbol available in every template."""
    return {'CURRENCY_SYMBOL': settings.CURRENCY_SYMBOL}
