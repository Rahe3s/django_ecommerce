import uuid

from django.test import TestCase
from django.urls import reverse

from ecom_proj1.testing import make_product
from product.models import Category, products


class ProductPageTests(TestCase):
    def test_product_page_renders(self):
        product, variant = make_product(stock=3)
        response = self.client.get(reverse('product_catalogue', args=[product.uid]))
        self.assertContains(response, product.product_name)
        self.assertContains(response, reverse('add_to_cart', args=[product.uid]))

    def test_out_of_stock_variants_are_not_offered(self):
        product, variant = make_product(stock=0)
        response = self.client.get(reverse('product_catalogue', args=[product.uid]))
        self.assertFalse(response.context['is_in_stock'])

    def test_unknown_product_is_404(self):
        self.assertEqual(self.client.get(reverse('product_catalogue', args=[uuid.uuid4()])).status_code, 404)


class SlugTests(TestCase):
    def test_duplicate_names_get_unique_slugs(self):
        category = Category.objects.create(category_name='Shirts')
        again = Category.objects.create(category_name='Shirts')
        self.assertNotEqual(category.slug, again.slug)
        first = products.objects.create(product_name='Blue Shirt', category=category, price=1, product_description='x')
        second = products.objects.create(product_name='Blue Shirt', category=category, price=1, product_description='x')
        self.assertEqual((first.slug, second.slug), ('blue-shirt', 'blue-shirt-2'))
        first.save()  # re-saving keeps its own slug
        self.assertEqual(first.slug, 'blue-shirt')


class ShopFilterTests(TestCase):
    def setUp(self):
        self.shirt, _ = make_product(name='Linen Shirt')
        self.pants, _ = make_product(name='Cargo Pants')

    def filter(self, **params):
        return self.client.get(reverse('filter_shop'), params).json()['html']

    def test_search(self):
        html = self.filter(search='linen')
        self.assertIn('Linen Shirt', html)
        self.assertNotIn('Cargo Pants', html)

    def test_category_filter(self):
        html = self.filter(category=str(self.pants.category_id))
        self.assertIn('Cargo Pants', html)
        self.assertNotIn('Linen Shirt', html)

    def test_invalid_category_does_not_crash(self):
        self.assertNotIn('Linen Shirt', self.filter(category='not-a-uuid'))
