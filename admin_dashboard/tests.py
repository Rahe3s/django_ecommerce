import uuid

from django.test import TestCase
from django.urls import reverse

from admin_dashboard import urls as dashboard_urls
from ecom_proj1.testing import make_order, make_product, make_user
from payment.models import Wallet


def all_dashboard_urls():
    """Every dashboard URL, with a random UUID for routes that need one."""
    for pattern in dashboard_urls.urlpatterns:
        kwargs = {name: uuid.uuid4() for name in pattern.pattern.converters}
        yield pattern.name, reverse(pattern.name, kwargs=kwargs)


POST_ONLY = {
    'block_user', 'unblock_user', 'delete_category', 'delete_product',
    'delete_product_variant', 'delete_coupon', 'delete_banner',
    'approve_return', 'reject_return',
}


class DashboardAccessTests(TestCase):
    def test_anonymous_is_redirected_to_login_everywhere(self):
        for name, url in all_dashboard_urls():
            for method in (self.client.get, self.client.post):
                response = method(url)
                self.assertEqual(response.status_code, 302, f'{name} {method.__name__}')
                self.assertIn(reverse('login_page'), response['Location'], name)

    def test_regular_customer_is_redirected_everywhere(self):
        self.client.force_login(make_user())
        for name, url in all_dashboard_urls():
            response = self.client.post(url)
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse('login_page'), response['Location'], name)

    def test_staff_can_open_list_pages(self):
        from ecom_proj1.testing import make_coupon
        from home.models import Banner
        self.client.force_login(make_user(staff=True))
        # Rows on every page, so the row templates (delete buttons etc.) render.
        make_product()
        make_coupon()
        Banner.objects.create(title='Main', position='homepage')
        make_order(make_user(), order_status='delivered', return_status='requested')
        for name in ('admin_dashboard', 'user_management', 'category_management',
                     'product_management', 'banner_coupon', 'order_management'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_state_changing_views_reject_get(self):
        self.client.force_login(make_user(staff=True))
        for name, url in all_dashboard_urls():
            if name in POST_ONLY:
                self.assertEqual(self.client.get(url).status_code, 405, name)

    def test_staff_can_delete_product_with_post(self):
        self.client.force_login(make_user(staff=True))
        product, _ = make_product()
        self.client.post(reverse('delete_product', args=[product.uid]))
        self.assertFalse(type(product).objects.filter(uid=product.uid).exists())

    def test_staff_cannot_block_themselves(self):
        admin = make_user(staff=True)
        self.client.force_login(admin)
        self.client.post(reverse('block_user', args=[admin.uid]))
        admin.refresh_from_db()
        self.assertTrue(admin.is_active)

    def test_order_management_rejects_unknown_status(self):
        self.client.force_login(make_user(staff=True))
        order = make_order(make_user())
        self.client.post(reverse('order_management'), {
            'order_uid': order.uid, 'order_status': 'hacked', 'payment_status': 'paid'})
        order.refresh_from_db()
        self.assertEqual(order.order_status, 'processing')
        self.assertEqual(order.payment_status, 'pending')

    def test_approve_return_refunds_paid_order_to_wallet(self):
        self.client.force_login(make_user(staff=True))
        customer = make_user()
        order = make_order(customer, payment_status='paid', order_status='delivered', return_status='requested')
        self.client.post(reverse('approve_return', args=[order.uid]))
        order.refresh_from_db()
        self.assertEqual(order.return_status, 'approved')
        self.assertEqual(order.payment_status, 'refunded')
        self.assertEqual(Wallet.objects.get(user=customer).balance, order.final_amount)
