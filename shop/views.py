import uuid

from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string

from product.models import Category, products


def shop(request):
    products_list = products.objects.prefetch_related('product_images').order_by('-created_date')
    categories = Category.objects.all()
    return render(request, 'shop/shop.html', {'products_list': products_list, 'categories': categories})


def filter_shop(request):
    search_query = request.GET.get('search', '').strip()
    category_uid = request.GET.get('category', '').strip()

    products_list = products.objects.prefetch_related('product_images').order_by('-created_date')

    if search_query:
        products_list = products_list.filter(product_name__icontains=search_query)

    if category_uid:
        try:
            products_list = products_list.filter(category_id=uuid.UUID(category_uid))
        except ValueError:
            products_list = products_list.none()  # not a valid category id

    html = render_to_string('shop/product_list.html', {'products_list': products_list}, request=request)
    return JsonResponse({'html': html})
