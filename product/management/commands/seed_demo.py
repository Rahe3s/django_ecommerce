"""
Fill an empty database with demo data:

    python manage.py seed_demo --admin-phone 9000000000 --admin-password "Choose-a-strong-one"

Creates categories, products with size/colour variants, generated
placeholder images (no copyrighted photos), banners, a coupon and a staff
user for the custom dashboard. Safe to run twice: existing rows are reused.
"""
import io
import random

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image, ImageDraw

from home.models import Banner
from orders.models import Coupons
from product.models import Category, ProductVariant, productImages, products

CATALOGUE = {
    'Shirts': [('Northwind Oxford Shirt', 1299), ('Harbor Linen Shirt', 1499), ('Field Check Shirt', 999)],
    'T-Shirts': [('Everyday Crew Tee', 499), ('Pocket Tee', 599), ('Striped Breton Tee', 699)],
    'Pants': [('Utility Cargo Pants', 1799), ('Relaxed Chinos', 1599), ('Straight Denim', 1999)],
    'Hoodies': [('Fleece Pullover Hoodie', 2199), ('Zip Track Hoodie', 2399)],
}
COLOURS = {'red': (176, 58, 46), 'blue': (41, 98, 160), 'green': (46, 125, 80), 'black': (40, 40, 40)}


def placeholder_image(label, rgb, size=(600, 600)):
    """A plain coloured PNG with a text label, generated on the fly."""
    image = Image.new('RGB', size, rgb)
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 20, size[0] - 20, size[1] - 20], outline=(255, 255, 255), width=4)
    draw.text((40, size[1] // 2 - 10), label, fill=(255, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    return ContentFile(buffer.getvalue())


class Command(BaseCommand):
    help = 'Create demo catalogue data, banners, a coupon and a staff user.'

    def add_arguments(self, parser):
        parser.add_argument('--admin-phone', default='9000000000')
        parser.add_argument('--admin-password', help='Password for the demo staff user (required to create it).')

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(42)  # same demo data every time
        created = 0

        for category_name, items in CATALOGUE.items():
            category, _ = Category.objects.get_or_create(category_name=category_name)
            if not category.category_image:
                category.category_image.save(f'{category.slug}.png', placeholder_image(category_name, (90, 90, 90)))

            for product_name, price in items:
                product, was_created = products.objects.get_or_create(
                    product_name=product_name,
                    defaults={'category': category, 'price': price,
                              'product_description': f'{product_name}: a demo product for this shop.'},
                )
                if not was_created:
                    continue
                created += 1
                colours = rng.sample(list(COLOURS), 2)
                for colour in colours:
                    productImages.objects.create(
                        product=product,
                        image=ContentFile(placeholder_image(f'{product_name} ({colour})', COLOURS[colour]).read(),
                                          name=f'{product.slug}-{colour}.png'),
                    )
                    for size in ('S', 'M', 'L', 'XL'):
                        ProductVariant.objects.create(product=product, size=size, color=colour,
                                                      stock=rng.randint(0, 15))

        for position, title in (('homepage', 'New season essentials'), ('shoppage', 'About our shop')):
            if not Banner.objects.filter(position=position).exists():
                banner = Banner(title=title, description='Demo banner', position=position)
                banner.image.save(f'{position}.png', placeholder_image(title, (30, 60, 90), (1200, 500)), save=False)
                banner.save()

        Coupons.objects.get_or_create(name='WELCOME100', defaults={
            'description': '100 off orders over 999', 'min_amount': 999, 'discount': 100})

        User = get_user_model()
        phone, password = options['admin_phone'], options['admin_password']
        if not User.objects.filter(phone=phone).exists():
            if not password:
                raise CommandError('Pass --admin-password to create the demo staff user.')
            User.objects.create_superuser(phone=phone, password=password, first_name='Demo', last_name='Admin')
            self.stdout.write(f'Created staff user {phone}.')

        self.stdout.write(self.style.SUCCESS(f'Demo data ready ({created} new products).'))
