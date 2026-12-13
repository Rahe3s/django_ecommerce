from django.contrib import messages
from django.shortcuts import redirect, render

from product.models import Category, products

from .forms import ContactForm
from .models import Banner


def get_banner(position):
    """
    The newest banner for a page position, or None.
    (Banner.objects.get() crashed the page when there were 0 or 2+ banners.)
    """
    return Banner.objects.filter(position=position).order_by('-updated_at').first()


def home(request):
    return render(request, 'home/home.html', {
        'banner': get_banner('homepage'),
        'categories': Category.objects.all(),
        'products_list': products.objects.prefetch_related('product_images').order_by('-created_date')[:4],
    })


def contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Thank you! Your message has been sent.")
            return redirect('contact')
        messages.error(request, "Please correct the errors in the form.")
    else:
        form = ContactForm()
    return render(request, 'home/contact.html', {'banner': get_banner('homepage'), 'form': form})


def about(request):
    return render(request, 'home/about.html', {
        'banner': get_banner('homepage'),
        'about_banner': get_banner('shoppage'),
    })
