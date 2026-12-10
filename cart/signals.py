from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from . import session_cart


@receiver(user_logged_in)
def merge_guest_cart_on_login(sender, request, user, **kwargs):
    # login() keeps the session data, so the guest cart is still there.
    if request is not None:
        session_cart.merge_into_user_cart(request.session, user)
