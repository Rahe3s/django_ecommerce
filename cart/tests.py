from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from cart.models import CartItem
from ecom_proj1.testing import make_product, make_user


class GuestCartTests(TestCase):
    def setUp(self):
        self.product, self.variant = make_product(price=500, stock=5)

    def add(self, quantity=1, **extra):
        data = {'size': self.variant.size, 'color': self.variant.color, 'quantity': quantity, **extra}
        return self.client.post(reverse('add_to_cart', args=[self.product.uid]), data)

    def test_add_update_remove(self):
        self.add(2)
        self.assertEqual(self.client.session['cart'], {str(self.variant.uid): 2})

        item_id = str(self.variant.uid)
        response = self.client.post(reverse('update_cart'), {'item_id': item_id, 'new_quantity': 3})
        self.assertEqual(response.json()['cart_total'], 1500.0)

        response = self.client.post(reverse('remove_from_cart'), {'item_id': item_id})
        self.assertTrue(response.json()['success'])
        self.assertEqual(self.client.session['cart'], {})

    def test_cannot_add_more_than_stock(self):
        self.add(6)
        self.assertNotIn(str(self.variant.uid), self.client.session.get('cart', {}))

    def test_rejects_zero_and_negative_quantities(self):
        for bad in (0, -3, 'abc'):
            self.add(bad)
        self.assertEqual(self.client.session.get('cart', {}), {})
        self.add(1)
        response = self.client.post(reverse('update_cart'), {'item_id': str(self.variant.uid), 'new_quantity': 0})
        self.assertEqual(response.status_code, 400)

    def test_price_includes_variant_adjustment(self):
        self.variant.price_adjustment = Decimal('50.00')
        self.variant.save()
        self.add(2)
        response = self.client.get(reverse('cart'))
        self.assertEqual(response.context['total_price'], Decimal('1100.00'))

    def test_add_to_cart_requires_post(self):
        self.assertEqual(self.client.get(reverse('add_to_cart', args=[self.product.uid])).status_code, 405)


class CartMergeTests(TestCase):
    def test_guest_cart_is_merged_on_login(self):
        product, variant = make_product(stock=5)
        user = make_user(password='Str0ng-pass-123')
        self.client.post(reverse('add_to_cart', args=[product.uid]),
                         {'size': variant.size, 'color': variant.color, 'quantity': 2})

        self.client.post(reverse('login_page'), {'phone': user.phone, 'password': 'Str0ng-pass-123'})

        item = CartItem.objects.get(cart__user=user)
        self.assertEqual(item.quantity, 2)
        self.assertNotIn('cart', self.client.session)

    def test_logged_in_user_cart_is_isolated(self):
        owner, other = make_user(), make_user()
        product, variant = make_product()
        self.client.force_login(owner)
        self.client.post(reverse('add_to_cart', args=[product.uid]),
                         {'size': variant.size, 'color': variant.color, 'quantity': 1})
        item = CartItem.objects.get(cart__user=owner)

        self.client.force_login(other)
        response = self.client.post(reverse('remove_from_cart'), {'item_id': item.id})
        self.assertEqual(response.status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=item.pk).exists())
