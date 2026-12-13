"""
The guest (not logged in) cart, stored in the session.

Format: request.session['cart'] = {"<variant uid>": quantity, ...}
The variant uid doubles as the item id in the page, so ids never collide.
Prices are never stored here; they are always read from the database.
"""
from product.models import ProductVariant

from .models import Cart, CartItem

SESSION_KEY = 'cart'


def get(session):
    cart = session.get(SESSION_KEY) or {}
    if isinstance(cart, list):  # sessions created by the old list-based format
        cart = {item['product_variant_id']: int(item['quantity']) for item in cart}
    return cart


def save(session, cart):
    session[SESSION_KEY] = cart
    session.modified = True


def merge_into_user_cart(session, user):
    """Move the guest cart into the user's database cart, capped at stock."""
    guest_cart = get(session)
    if not guest_cart:
        return
    user_cart, _ = Cart.objects.get_or_create(user=user)
    variants = ProductVariant.objects.filter(uid__in=list(guest_cart))
    for variant in variants:
        item, created = CartItem.objects.get_or_create(
            cart=user_cart, product_variant=variant, defaults={'quantity': 0})
        item.quantity = min(item.quantity + guest_cart[str(variant.uid)], variant.stock)
        if item.quantity > 0:
            item.save()
        else:
            item.delete()
    session.pop(SESSION_KEY, None)
