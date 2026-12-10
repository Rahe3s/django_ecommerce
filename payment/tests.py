from decimal import Decimal
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from cart.models import CartItem
from ecom_proj1.testing import make_address, make_coupon, make_user
from orders.tests import fill_cart
from payment.models import Order, OrderItem


class CodOrderTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.address = make_address(self.user)
        self.client.force_login(self.user)

    def place(self, **extra):
        data = {'selected_address': self.address.uid, 'payment_method': 'cod', **extra}
        return self.client.post(reverse('place_order'), data)

    def test_cod_order_creates_items_and_reduces_stock(self):
        variant = fill_cart(self.user, price=500, quantity=2, stock=10)
        coupon = make_coupon(min_amount=100, discount=100)
        response = self.place(coupon=coupon.uid)
        self.assertEqual(response.json()['status'], 'success')

        order = Order.objects.get(user=self.user)
        self.assertEqual(order.payment_method, 'cod')
        self.assertEqual(order.payment_status, 'pending')
        self.assertEqual(order.final_amount, Decimal('900'))
        self.assertEqual(order.coupon, coupon)
        item = OrderItem.objects.get(order=order)
        self.assertEqual((item.product_name, item.quantity), (variant.product.product_name, 2))
        variant.refresh_from_db()
        self.assertEqual(variant.stock, 8)
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())

    def test_empty_cart_cannot_be_ordered(self):
        self.assertEqual(self.place().status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_not_enough_stock_is_rejected_and_nothing_changes(self):
        variant = fill_cart(self.user, quantity=5, stock=10)
        variant.stock = 3
        variant.save()
        self.assertEqual(self.place().status_code, 400)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(CartItem.objects.filter(cart__user=self.user).exists())

    def test_cannot_use_someone_elses_address(self):
        fill_cart(self.user)
        other_address = make_address(make_user())
        response = self.place(selected_address=other_address.uid)
        self.assertEqual(response.status_code, 400)

    def test_second_submit_does_not_create_second_order(self):
        fill_cart(self.user)
        self.place()
        self.assertEqual(self.place().status_code, 400)  # cart is now empty
        self.assertEqual(Order.objects.count(), 1)


def fake_intent(**overrides):
    intent = {'id': 'pi_test_123', 'client_secret': 'secret', 'status': 'succeeded',
              'amount': 100000, 'currency': 'inr', 'metadata': {}}
    intent.update(overrides)
    return intent


class StripeFlowTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.address = make_address(self.user)
        self.client.force_login(self.user)
        self.variant = fill_cart(self.user, price=500, quantity=2)  # 1000 INR = 100000 paise

    def start_payment(self):
        response = self.client.post(reverse('place_order'), {
            'selected_address': self.address.uid, 'payment_method': 'credit_card'})
        self.assertEqual(response.json()['status'], 'redirect')
        with mock.patch('stripe.PaymentIntent.create', return_value=fake_intent()) as create:
            self.assertEqual(self.client.get(reverse('payment_page')).status_code, 200)
        self.assertEqual(create.call_args.kwargs['amount'], 100000)
        self.assertEqual(create.call_args.kwargs['currency'], 'inr')

    def finish(self, **intent_overrides):
        intent = fake_intent(metadata={'user_id': str(self.user.pk)}, **intent_overrides)
        with mock.patch('stripe.PaymentIntent.retrieve', return_value=intent):
            return self.client.post(reverse('payment_success'), '{}', content_type='application/json')

    def test_verified_payment_creates_one_paid_order(self):
        self.start_payment()
        response = self.finish()
        self.assertEqual(response.json()['status'], 'success')
        order = Order.objects.get()
        self.assertEqual(order.payment_status, 'paid')
        self.assertEqual(order.stripe_payment_intent, 'pi_test_123')
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 8)

    def test_success_without_payment_in_progress_is_refused(self):
        response = self.client.post(reverse('payment_success'), '{}', content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_unpaid_intent_is_refused(self):
        self.start_payment()
        self.assertEqual(self.finish(status='requires_payment_method').status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_amount_mismatch_is_refused(self):
        self.start_payment()
        self.assertEqual(self.finish(amount=100).status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_replay_returns_same_order(self):
        self.start_payment()
        first = self.finish().json()['order_uid']
        # Simulate the success call arriving again with the same session data.
        session = self.client.session
        session['order_data'] = {'payment_intent_id': 'pi_test_123', 'amount': 100000,
                                 'address_id': str(self.address.uid), 'coupon_id': None}
        session.save()
        second = self.finish().json()['order_uid']
        self.assertEqual(first, second)
        self.assertEqual(Order.objects.count(), 1)

    def test_success_page_renders_for_owner(self):
        self.start_payment()
        uid = self.finish().json()['order_uid']
        self.assertEqual(self.client.get(reverse('success_page', args=[uid])).status_code, 200)
