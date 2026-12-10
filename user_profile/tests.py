from django.test import TestCase
from django.urls import reverse

from ecom_proj1.testing import make_address, make_order, make_user
from orders.models import Address
from payment.models import Wallet


class ProfileLoginRequiredTests(TestCase):
    def test_profile_pages_require_login(self):
        for name in ('your_profile', 'edit_profile', 'your_orders', 'your_addresses', 'your_wallet'):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse('login_page'), response['Location'], name)


class OrderOwnershipTests(TestCase):
    def setUp(self):
        self.owner = make_user()
        self.other = make_user()

    def test_other_user_cannot_cancel_order(self):
        order = make_order(self.owner, payment_status='paid')
        self.client.force_login(self.other)
        response = self.client.post(reverse('cancel_order', args=[order.uid]))
        self.assertEqual(response.status_code, 404)
        order.refresh_from_db()
        self.assertEqual(order.order_status, 'processing')
        self.assertFalse(Wallet.objects.filter(balance__gt=0).exists())

    def test_owner_cancel_refunds_paid_order(self):
        order = make_order(self.owner, payment_status='paid')
        self.client.force_login(self.owner)
        self.client.post(reverse('cancel_order', args=[order.uid]))
        order.refresh_from_db()
        self.assertEqual(order.order_status, 'cancelled')
        self.assertEqual(order.payment_status, 'refunded')
        self.assertEqual(Wallet.objects.get(user=self.owner).balance, order.final_amount)

    def test_cancel_and_return_reject_get(self):
        order = make_order(self.owner, order_status='delivered')
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('cancel_order', args=[order.uid])).status_code, 405)
        self.assertEqual(self.client.get(reverse('return_order', args=[order.uid])).status_code, 405)

    def test_other_user_cannot_request_return(self):
        order = make_order(self.owner, order_status='delivered')
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse('return_order', args=[order.uid])).status_code, 404)

    def test_other_user_cannot_view_success_page(self):
        order = make_order(self.owner)
        self.client.force_login(self.other)
        response = self.client.get(reverse('success_page', args=[order.uid]))
        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)

    def test_other_user_cannot_delete_address(self):
        address = make_address(self.owner)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse('delete_address', args=[address.uid])).status_code, 404)
        self.assertTrue(Address.objects.filter(uid=address.uid).exists())


class ProfilePagesRenderTests(TestCase):
    def test_pages_render_with_data(self):
        user = make_user()
        make_address(user)
        make_order(user, order_status='delivered')
        make_order(user)
        self.client.force_login(user)
        for name in ('your_profile', 'your_orders', 'your_addresses', 'your_wallet', 'edit_profile'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        page = self.client.get(reverse('your_orders')).content.decode()
        self.assertIn('Request Return', page)
        self.assertIn('csrfmiddlewaretoken', page)


class OrderDetailTests(TestCase):
    def test_owner_sees_details_and_item_names(self):
        from payment.models import OrderItem
        from ecom_proj1.testing import make_product
        user = make_user()
        order = make_order(user)
        product, variant = make_product(name='Oxford Shirt')
        OrderItem.objects.create(order=order, product_variant=variant, product_name='Oxford Shirt',
                                 size='M', color='black', quantity=2, price=500)
        self.client.force_login(user)
        response = self.client.get(reverse('order_detail', args=[order.uid]))
        self.assertContains(response, 'Oxford Shirt')
        self.assertContains(response, '1000')
        self.assertContains(self.client.get(reverse('your_orders')), 'Oxford Shirt')

    def test_other_user_gets_404(self):
        order = make_order(make_user())
        self.client.force_login(make_user())
        self.assertEqual(self.client.get(reverse('order_detail', args=[order.uid])).status_code, 404)
