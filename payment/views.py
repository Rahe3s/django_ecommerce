import logging

import stripe
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from orders.models import Address

from .models import Order, OrderItem
from .services import OrderError, calculate_totals, check_stock, create_order_from_cart, to_minor_units

logger = logging.getLogger(__name__)

stripe.api_key = settings.STRIPE_SECRET_KEY


def _get_user_address(user, address_uid):
    try:
        return Address.objects.get(uid=address_uid, user=user)
    except Exception:
        return None


@login_required
@require_POST
def place_order(request):
    address = _get_user_address(request.user, request.POST.get('selected_address'))
    if address is None:
        return JsonResponse({'status': 'error', 'message': 'Please select one of your addresses.'}, status=400)

    payment_method = request.POST.get('payment_method')
    coupon_uid = request.POST.get('coupon') or None

    try:
        if payment_method == 'cod':
            order = create_order_from_cart(
                user=request.user, address=address, coupon_uid=coupon_uid,
                payment_method='cod', payment_status='pending',
            )
            return JsonResponse({'status': 'success', 'order_id': str(order.uid),
                                 'redirect_url': reverse('success_page', args=[order.uid])})

        if payment_method == 'credit_card':
            totals = calculate_totals(request.user, coupon_uid)
            check_stock(totals.items)
            # Only the customer's choices go in the session. Amounts are
            # always recalculated on the server.
            request.session['order_data'] = {
                'address_id': str(address.uid),
                'coupon_id': coupon_uid,
            }
            return JsonResponse({'status': 'redirect', 'url': reverse('payment_page')})

        return JsonResponse({'status': 'error', 'message': 'Please choose a payment method.'}, status=400)

    except OrderError as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    except Exception:
        logger.exception('place_order failed')
        return JsonResponse({'status': 'error', 'message': 'Something went wrong. Please try again.'}, status=500)


@login_required
def payment_page(request):
    order_data = request.session.get('order_data')
    if not order_data:
        return redirect('checkout')

    try:
        totals = calculate_totals(request.user, order_data.get('coupon_id'))
        check_stock(totals.items)
        amount = to_minor_units(totals.final_total)

        intent = stripe.PaymentIntent.create(
            amount=amount,
            currency=settings.CURRENCY,
            payment_method_types=['card'],
            metadata={'user_id': str(request.user.pk)},
        )
    except OrderError as e:
        messages.error(request, str(e))
        return redirect('checkout')
    except Exception:
        logger.exception('Creating PaymentIntent failed')
        messages.error(request, 'Could not start the payment. Please try again.')
        return redirect('checkout')

    # Remember which PaymentIntent belongs to this checkout and its amount,
    # so payment_success can verify them with Stripe.
    order_data['payment_intent_id'] = intent['id']
    order_data['amount'] = amount
    request.session['order_data'] = order_data

    return render(request, 'payment/payment.html', {
        'client_secret': intent['client_secret'],
        'STRIPE_PUBLIC_KEY': settings.STRIPE_PUBLIC_KEY,
        'order_total': totals.final_total,
    })


@login_required
@require_POST
def payment_success(request):
    order_data = request.session.get('order_data') or {}
    intent_id = order_data.get('payment_intent_id')
    if not intent_id:
        return JsonResponse({'status': 'error', 'message': 'No payment in progress.'}, status=400)

    # Called twice for the same payment (double click, page refresh)?
    # Return the order that already exists instead of creating another one.
    existing = Order.objects.filter(stripe_payment_intent=intent_id, user=request.user).first()
    if existing:
        return JsonResponse({'status': 'success', 'order_uid': str(existing.uid),
                             'redirect_url': reverse('success_page', args=[existing.uid])})

    # Ask Stripe whether the payment really succeeded. The browser's word is not enough.
    try:
        intent = stripe.PaymentIntent.retrieve(intent_id)
    except Exception:
        logger.exception('Retrieving PaymentIntent %s failed', intent_id)
        return JsonResponse({'status': 'error', 'message': 'Could not verify the payment.'}, status=502)

    if (intent['status'] != 'succeeded'
            or intent['amount'] != order_data.get('amount')
            or intent['currency'] != settings.CURRENCY
            or intent['metadata'].get('user_id') != str(request.user.pk)):
        logger.warning('PaymentIntent %s failed verification', intent_id)
        return JsonResponse({'status': 'error', 'message': 'Payment could not be verified.'}, status=400)

    address = _get_user_address(request.user, order_data.get('address_id'))
    if address is None:
        return JsonResponse({'status': 'error', 'message': 'Address not found.'}, status=400)

    try:
        order = create_order_from_cart(
            user=request.user, address=address, coupon_uid=order_data.get('coupon_id'),
            payment_method='credit_card', payment_status='paid',
            stripe_payment_intent=intent_id, expected_total=intent['amount'],
        )
    except OrderError as e:
        logger.error('Paid PaymentIntent %s could not become an order: %s', intent_id, e)
        return JsonResponse({'status': 'error', 'message': str(e)}, status=409)

    request.session.pop('order_data', None)
    return JsonResponse({'status': 'success', 'order_uid': str(order.uid),
                         'redirect_url': reverse('success_page', args=[order.uid])})


@login_required
def success_page(request, uid):
    try:
        order = Order.objects.get(uid=uid, user=request.user)
    except Order.DoesNotExist:
        messages.error(request, "Order not found.")
        return redirect('home')

    context = {
        'order_id': order.uid,
        'order_total_items': OrderItem.objects.filter(order=order).count(),
        'cart_total': order.cart_total,
        'discount_amount': order.discount_amount,
        'final_amount': order.final_amount,
        'payment_method': order.get_payment_method_display(),
        'year': timezone.now().year,
    }
    return render(request, 'payment/success.html', context)


@login_required
def payment_cancel(request):
    request.session.pop('order_data', None)
    messages.info(request, 'Your payment has been cancelled.')
    return render(request, 'payment/cancel.html')
