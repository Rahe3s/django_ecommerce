from django.db.models import Sum
from django.shortcuts import get_object_or_404, render

from .models import products


def products_catalogue(request, uid):
    product = get_object_or_404(products, uid=uid)
    product_variants = product.variants.all()
    total_stock = product_variants.aggregate(total_stock=Sum('stock'))['total_stock'] or 0

    # Only offer sizes and colours that are actually in stock.
    in_stock = product_variants.filter(stock__gt=0)
    return render(request, 'product/product_catalogue.html', {
        'product': product,
        'product_images': product.product_images.all(),
        'product_variants': product_variants,
        'unique_sizes': in_stock.values_list('size', flat=True).distinct(),
        'unique_colors': in_stock.values_list('color', flat=True).distinct(),
        'is_in_stock': total_stock > 0,
    })
