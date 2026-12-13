"""Small factory helpers shared by the app test suites."""
import itertools
from decimal import Decimal

from accounts.models import User_Details
from orders.models import Address, Coupons
from payment.models import Order
from product.models import Category, ProductVariant, products

_counter = itertools.count(1)


def make_user(staff=False, password='Str0ng-pass-123', **extra):
    n = next(_counter)
    user = User_Details(
        phone=extra.pop('phone', f'90000{n:05d}'),
        first_name=extra.pop('first_name', f'User{n}'),
        last_name='Test',
        email=extra.pop('email', f'user{n}@example.com'),
        is_staff=staff,
        **extra,
    )
    user.set_password(password)
    user.save()
    return user


def make_product(price=500, stock=10, size='M', color='black', name=None):
    n = next(_counter)
    category = Category.objects.create(category_name=f'Category {n}')
    product = products.objects.create(
        product_name=name or f'Product {n}',
        category=category,
        price=price,
        product_description='A test product',
    )
    variant = ProductVariant.objects.create(product=product, size=size, color=color, stock=stock)
    return product, variant


def make_address(user):
    return Address.objects.create(
        user=user, name='Test Person', state='Kerala', phone='9000000000',
        address='1 Test Street', PIN='682001', place='Kochi', district='Ernakulam',
    )


def make_coupon(min_amount=100, discount=50):
    n = next(_counter)
    return Coupons.objects.create(name=f'SAVE{n}', description='test', min_amount=min_amount, discount=discount)


def make_order(user, **fields):
    defaults = dict(
        address=make_address(user),
        cart_total=Decimal('500.00'),
        final_amount=Decimal('500.00'),
        payment_method='cod',
        payment_status='pending',
        order_status='processing',
    )
    defaults.update(fields)
    return Order.objects.create(user=user, **defaults)
