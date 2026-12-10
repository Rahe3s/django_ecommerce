from django.test import TestCase
from django.urls import reverse

from ecom_proj1.testing import make_user


class LogoutTests(TestCase):
    def test_logout_requires_post(self):
        self.client.force_login(make_user())
        self.assertEqual(self.client.get(reverse('logout_page')).status_code, 405)
        self.client.post(reverse('logout_page'))
        self.assertNotIn('_auth_user_id', self.client.session)
