from decimal import Decimal

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from product.models import ProductVariant, products

from . import session_cart
from .models import Cart, CartItem


def _parse_quantity(raw):
    """Return a positive int, or None if the value is not a valid quantity."""
    try:
        quantity = int(raw)
    except (TypeError, ValueError):
        return None
    return quantity if quantity >= 1 else None


def _cart_lines(request):
    """
    The cart as a list of dicts for the template: id, variant, product,
    quantity, total_price. Works for both logged-in users and guests.
    """
    lines = []
    if request.user.is_authenticated:
        items = (CartItem.objects.filter(cart__user=request.user)
                 .select_related('product_variant__product')
                 .prefetch_related('product_variant__product__product_images')
                 .order_by('added_date'))
        for item in items:
            lines.append({'id': item.id, 'variant': item.product_variant,
                          'product': item.product_variant.product, 'quantity': item.quantity})
    else:
        guest_cart = session_cart.get(request.session)
        variants = (ProductVariant.objects.filter(uid__in=list(guest_cart))
                    .select_related('product').prefetch_related('product__product_images'))
        for variant in variants:
            lines.append({'id': str(variant.uid), 'variant': variant,
                          'product': variant.product, 'quantity': guest_cart[str(variant.uid)]})

    for line in lines:
        line['images'] = line['product'].product_images.all()
        line['total_price'] = line['variant'].unit_price * line['quantity']
    return lines


def cart(request):
    lines = _cart_lines(request)
    return render(request, 'cart/cart.html', {
        'cart_items': lines,
        'total_price': sum((line['total_price'] for line in lines), Decimal('0')),
        'is_cart_empty': not lines,
    })


@require_POST
def add_to_cart(request, uid):
    product = get_object_or_404(products, uid=uid)
    quantity = _parse_quantity(request.POST.get('quantity', 1))
    if quantity is None:
        messages.error(request, "Please enter a valid quantity.")
        return redirect('product_catalogue', uid=uid)

    variant = ProductVariant.objects.filter(
        product=product, size=request.POST.get('size'), color=request.POST.get('color')).first()
    if variant is None:
        messages.error(request, "That size and colour combination is not available.")
        return redirect('product_catalogue', uid=uid)

    if request.user.is_authenticated:
        user_cart, _ = Cart.objects.get_or_create(user=request.user)
        item = CartItem.objects.filter(cart=user_cart, product_variant=variant).first()
        current = item.quantity if item else 0
    else:
        guest_cart = session_cart.get(request.session)
        current = guest_cart.get(str(variant.uid), 0)

    if current + quantity > variant.stock:
        messages.error(request, f"Sorry, only {variant.stock} in stock (you already have {current} in your cart).")
        return redirect('product_catalogue', uid=uid)

    if request.user.is_authenticated:
        if item:
            item.quantity = current + quantity
            item.save()
        else:
            CartItem.objects.create(cart=user_cart, product_variant=variant, quantity=quantity)
    else:
        guest_cart[str(variant.uid)] = current + quantity
        session_cart.save(request.session, guest_cart)

    messages.success(request, "Product added to your cart.")
    return redirect('cart')


def _cart_total(request):
    return float(sum((line['total_price'] for line in _cart_lines(request)), Decimal('0')))


@require_POST
def update_cart(request):
    item_id = request.POST.get('item_id')
    quantity = _parse_quantity(request.POST.get('new_quantity'))
    if not item_id or quantity is None:
        return JsonResponse({'success': False, 'message': 'Please enter a quantity of 1 or more.'}, status=400)

    try:
        if request.user.is_authenticated:
            item = CartItem.objects.select_related('product_variant__product').get(
                cart__user=request.user, id=item_id)
            variant = item.product_variant
        else:
            guest_cart = session_cart.get(request.session)
            if item_id not in guest_cart:
                raise CartItem.DoesNotExist
            variant = ProductVariant.objects.select_related('product').get(uid=item_id)
    except (CartItem.DoesNotExist, ProductVariant.DoesNotExist, ValueError, ValidationError):
        return JsonResponse({'success': False, 'message': 'Item not found in cart.'}, status=404)

    if quantity > variant.stock:
        return JsonResponse({'success': False, 'message': f'Only {variant.stock} in stock.'}, status=400)

    if request.user.is_authenticated:
        item.quantity = quantity
        item.save()
    else:
        guest_cart[item_id] = quantity
        session_cart.save(request.session, guest_cart)

    return JsonResponse({
        'success': True,
        'item_total': float(variant.unit_price * quantity),
        'cart_total': _cart_total(request),
    })


@require_POST
def remove_from_cart(request):
    item_id = request.POST.get('item_id')
    if request.user.is_authenticated:
        try:
            deleted, _ = CartItem.objects.filter(cart__user=request.user, id=item_id).delete()
        except (ValueError, ValidationError):
            deleted = 0
    else:
        guest_cart = session_cart.get(request.session)
        deleted = 1 if guest_cart.pop(item_id, None) is not None else 0
        session_cart.save(request.session, guest_cart)

    if not deleted:
        return JsonResponse({'success': False, 'message': 'Item not found in cart.'}, status=404)
    return JsonResponse({'success': True, 'cart_total': _cart_total(request)})
