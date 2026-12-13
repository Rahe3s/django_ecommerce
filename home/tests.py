from django.test import TestCase
from django.urls import reverse

from home.models import Banner, ContactMessage


class PublicPagesTests(TestCase):
    def test_pages_work_without_any_banner(self):
        for name in ('home', 'about', 'contact', 'shop'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_pages_work_with_several_banners(self):
        for i in range(2):
            Banner.objects.create(title=f'B{i}', position='homepage')
            Banner.objects.create(title=f'S{i}', position='shoppage')
        for name in ('home', 'about', 'contact'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


class ContactFormTests(TestCase):
    def test_message_is_saved(self):
        response = self.client.post(reverse('contact'), {
            'first_name': 'Ravi', 'last_name': 'K', 'email': 'ravi@example.com', 'message': 'Hello'}, follow=True)
        self.assertContains(response, 'Your message has been sent')
        self.assertEqual(ContactMessage.objects.get().email, 'ravi@example.com')

    def test_invalid_message_is_rejected(self):
        self.client.post(reverse('contact'), {'first_name': 'Ravi', 'email': 'not-an-email', 'message': ''})
        self.assertFalse(ContactMessage.objects.exists())


class FrontEndAssetsTests(TestCase):
    def test_storefront_pages_load_jquery_exactly_once(self):
        from ecom_proj1.testing import make_product
        product, _ = make_product()
        for url in (reverse('home'), reverse('shop'), reverse('cart'),
                    reverse('product_catalogue', args=[product.uid])):
            html = self.client.get(url).content.decode()
            self.assertEqual(html.count('jquery-3.7.1.min.js'), 1, url)
            self.assertNotIn('bootstrap/4.5.2', html, url)
