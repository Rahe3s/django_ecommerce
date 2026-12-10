from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST

from payment.services import OrderError, calculate_totals

from .forms import AddressForm
from .models import Address, Coupons


@login_required
def checkout(request):
    totals = calculate_totals(request.user)
    if not totals.items:
        messages.info(request, "Your cart is empty.")
        return redirect('cart')

    return render(request, 'checkout/checkout.html', {
        'cart_items': totals.items,
        'cart_total': totals.cart_total,
        # Only coupons the current cart qualifies for.
        'available_coupons': Coupons.objects.filter(min_amount__lte=totals.cart_total),
        'addresses': Address.objects.filter(user=request.user).order_by('-created_at'),
        'form': AddressForm(),
    })


@login_required
@require_POST
def add_address(request):
    form = AddressForm(request.POST)
    if not form.is_valid():
        return JsonResponse({
            'success': False,
            'message': "Invalid address details. Please correct the errors and try again.",
            'errors': form.errors,
        })

    address = form.save(commit=False)
    address.user = request.user
    address.save()

    addresses = Address.objects.filter(user=request.user).order_by('-created_at')
    return JsonResponse({
        'success': True,
        'message': "Address added successfully.",
        'address_list_html': render_to_string(
            'checkout/address_list_partial.html', {'addresses': addresses}, request=request),
    })


@login_required
@require_POST
def apply_coupon(request):
    # The cart total is calculated here from the database; any total the
    # browser sends is ignored.
    try:
        totals = calculate_totals(request.user, request.POST.get('coupon_uid') or None)
    except OrderError as e:
        return JsonResponse({'success': False, 'message': str(e)})

    if totals.coupon is None:
        return JsonResponse({'success': False, 'message': 'Please select a coupon.'})

    return JsonResponse({
        'success': True,
        'message': "Coupon applied successfully.",
        'discount': float(totals.discount),
        'order_total': float(totals.final_total),
    })
