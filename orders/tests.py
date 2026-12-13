from django.test import TestCase
from django.urls import reverse

from cart.models import Cart, CartItem
from ecom_proj1.testing import make_coupon, make_product, make_user


def fill_cart(user, price=500, quantity=2, stock=10):
    product, variant = make_product(price=price, stock=stock)
    cart, _ = Cart.objects.get_or_create(user=user)
    CartItem.objects.create(cart=cart, product_variant=variant, quantity=quantity)
    return variant


class CouponTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)
        fill_cart(self.user, price=500, quantity=2)  # cart total 1000

    def apply(self, coupon, **extra):
        return self.client.post(reverse('apply_coupon'), {'coupon_uid': coupon.uid, **extra}).json()

    def test_coupon_uses_server_side_total(self):
        coupon = make_coupon(min_amount=500, discount=100)
        # A fake cart_total from the browser is ignored.
        data = self.apply(coupon, cart_total='999999')
        self.assertTrue(data['success'])
        self.assertEqual(data['order_total'], 900.0)

    def test_coupon_minimum_is_enforced(self):
        data = self.apply(make_coupon(min_amount=5000, discount=100))
        self.assertFalse(data['success'])

    def test_discount_never_exceeds_cart_total(self):
        data = self.apply(make_coupon(min_amount=0, discount=5000))
        self.assertEqual(data['order_total'], 0.0)


class CheckoutTests(TestCase):
    def test_empty_cart_redirects_to_cart(self):
        self.client.force_login(make_user())
        self.assertRedirects(self.client.get(reverse('checkout')), reverse('cart'), fetch_redirect_response=False)

    def test_checkout_renders(self):
        user = make_user()
        fill_cart(user)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse('checkout')).status_code, 200)
