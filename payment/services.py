"""
Order logic shared by Cash on Delivery and card payments.

Every total is computed here on the server from the database. Nothing the
browser sends (cart total, prices) is trusted.
"""
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from cart.models import Cart, CartItem
from orders.models import Coupons
from product.models import ProductVariant

from .models import Order, OrderItem


class OrderError(Exception):
    """A problem the customer can fix (empty cart, stock, coupon...)."""


@dataclass
class CartTotals:
    items: list
    cart_total: Decimal
    coupon: Coupons | None
    discount: Decimal
    final_total: Decimal


def get_cart_items(user):
    """The user's cart items with variant and product loaded in one query."""
    return list(
        CartItem.objects.filter(cart__user=user)
        .select_related('product_variant__product')
        .order_by('added_date')
    )


def calculate_totals(user, coupon_uid=None):
    """Compute cart total, coupon discount and final total for a user's cart."""
    items = get_cart_items(user)
    cart_total = sum((item.product_variant.unit_price * item.quantity for item in items), Decimal('0'))

    coupon = None
    discount = Decimal('0')
    if coupon_uid:
        try:
            coupon = Coupons.objects.get(uid=coupon_uid)
        except (Coupons.DoesNotExist, ValidationError, ValueError):
            raise OrderError('Invalid coupon.')
        if cart_total < coupon.min_amount:
            raise OrderError(f'This coupon needs a minimum cart total of {coupon.min_amount}.')
        discount = min(Decimal(coupon.discount), cart_total)

    return CartTotals(items, cart_total, coupon, discount, cart_total - discount)


def check_stock(items):
    """Raise OrderError if the cart is empty or any item has too little stock."""
    if not items:
        raise OrderError('Your cart is empty.')
    for item in items:
        if item.quantity > item.product_variant.stock:
            raise OrderError(
                f'Only {item.product_variant.stock} left of {item.product_variant}. Please update your cart.'
            )


def to_minor_units(amount):
    """Convert an amount to the smallest currency unit for Stripe (e.g. rupees to paise)."""
    return int((Decimal(amount) * 100).quantize(Decimal('1')))


@transaction.atomic
def create_order_from_cart(*, user, address, coupon_uid, payment_method, payment_status,
                           stripe_payment_intent=None, expected_total=None):
    """
    Turn the user's cart into an order, all or nothing.

    The variants are locked (SELECT ... FOR UPDATE) while stock is checked and
    reduced, so two orders cannot both buy the last item. If anything fails,
    the transaction rolls back and the cart is left untouched.
    """
    items = get_cart_items(user)
    variant_ids = [item.product_variant_id for item in items]
    locked = {v.pk: v for v in ProductVariant.objects.select_for_update()
              .select_related('product').filter(pk__in=variant_ids)}
    for item in items:
        item.product_variant = locked[item.product_variant_id]

    check_stock(items)
    totals = calculate_totals(user, coupon_uid)

    if expected_total is not None and to_minor_units(totals.final_total) != expected_total:
        raise OrderError('Your cart changed during payment. Please contact support.')

    order = Order.objects.create(
        user=user,
        address=address,
        coupon=totals.coupon,
        cart_total=totals.cart_total,
        discount_amount=totals.discount,
        final_amount=totals.final_total,
        payment_method=payment_method,
        payment_status=payment_status,
        stripe_payment_intent=stripe_payment_intent,
    )

    for item in items:
        variant = item.product_variant
        OrderItem.objects.create(
            order=order,
            product_variant=variant,
            product_name=variant.product.product_name,
            size=variant.size,
            color=variant.color,
            quantity=item.quantity,
            price=variant.unit_price,
        )
        variant.stock -= item.quantity
        variant.save(update_fields=['stock'])

    Cart.objects.filter(user=user).delete()  # removes the cart and its items
    return order
