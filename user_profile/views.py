from django.shortcuts import render,redirect,get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from orders.models import Address
from payment.models import Order,Wallet
from django.core.paginator import Paginator
from django.contrib import messages
from django.db import transaction
from .forms import EditProfileForm
from orders.forms import AddressForm


@login_required
def user_profile_view(request):
    user = request.user
    return render(request,'user_profile/user_profile.html',{'user':user})


@login_required
def your_addresses(request):
    user = request.user
    addresses = Address.objects.filter(user=user).order_by('-created_at')
    return render(request,'user_profile/your_addresses.html',{'addresses' : addresses})


@login_required
def your_order(request):
    user = request.user
    # prefetch_related loads all items for the page in one extra query
    # instead of one query per order.
    orders = Order.objects.filter(user=user).prefetch_related('items').order_by('-created_at')
    paginator = Paginator(orders, 3)  # Show 3 orders per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, 'user_profile/your_order.html', {'page_obj': page_obj})


@login_required
def your_wallet(request):
    # Get the wallet for the logged-in user
    wallet, created = Wallet.objects.get_or_create(user=request.user, defaults={'balance': 0})
    context = {
        'wallet_balance': wallet.balance,
        'last_updated': wallet.updated_at,
        'created_date': wallet.created_at,
    }
    return render(request, 'user_profile/your_wallet.html', context)


@login_required
@require_POST
def cancel_order(request, uid):
    # Filtering by user means another customer's order returns 404.
    order = get_object_or_404(Order, uid=uid, user=request.user)

    # Check if the order can be canceled
    if order.order_status not in ['cancelled', 'delivered', 'returned']:
        try:
            with transaction.atomic():
                # If the payment is made, refund the amount
                if order.payment_status == 'paid':
                    wallet, _ = Wallet.objects.get_or_create(user=order.user, defaults={'balance': 0})
                    wallet.balance += order.final_amount
                    wallet.save()
                    order.payment_status = 'refunded'
                    messages.success(request, "Order cancelled. The amount has been refunded to your wallet.")
                else:
                    messages.success(request, "Order has been successfully cancelled.")

                order.order_status = 'cancelled'
                order.save()
        except Exception:
            messages.error(request, "An error occurred while cancelling the order.")
    else:
        messages.error(request, "This order cannot be cancelled.")

    return redirect('your_orders')


@login_required
@require_POST
def return_order(request, uid):
    order = get_object_or_404(Order, uid=uid, user=request.user)

    if order.order_status == 'delivered' and order.return_status == 'no_request':
        order.return_status = 'requested'  # Mark return as requested
        order.save()
        messages.success(request, "Return request submitted successfully.")
    else:
        messages.error(request, "Return request cannot be processed.")

    return redirect('your_orders')


@login_required
def order_detail(request, uid):
    order = get_object_or_404(
        Order.objects.select_related('address', 'coupon').prefetch_related('items'),
        uid=uid, user=request.user,
    )
    return render(request, 'user_profile/order_detail.html', {'order': order})


@login_required
def edit_profile(request):
    user = request.user
    if request.method == 'POST':
        form = EditProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            return redirect('your_profile')
    else:
        form = EditProfileForm(instance=user)

    return render(request, 'user_profile/edit_profile.html', {'form': form, 'user': user})


@login_required
def edit_address(request, uid):
    address = get_object_or_404(Address, uid=uid, user=request.user)  # Ensure the address belongs to the user
    if request.method == 'POST':
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            return redirect('your_addresses')
    else:
        form = AddressForm(instance=address)
    return render(request, 'user_profile/edit_address.html', {'form': form})


@login_required
@require_POST
def delete_address(request, uid):
    address = get_object_or_404(Address, uid=uid, user=request.user)
    address.delete()
    messages.success(request, "Address deleted successfully!")
    return redirect('your_addresses')
