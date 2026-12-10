from django.db import models
from django.utils.text import slugify
from decimal import Decimal
import uuid
from .validators import validate_image_size


def unique_slug(instance, value):
    """
    Slug for `value` that no other row of the same model uses.
    'Blue Shirt' -> 'blue-shirt', then 'blue-shirt-2', 'blue-shirt-3', ...
    (Previously two products with the same name crashed with IntegrityError.)
    """
    base = slugify(value) or 'item'
    slug, n = base, 2
    model = type(instance)
    while model.objects.filter(slug=slug).exclude(pk=instance.pk).exists():
        slug = f'{base}-{n}'
        n += 1
    return slug


class Category(models.Model):
    uid = models.UUIDField(primary_key=True , editable=False , default=uuid.uuid4)
    category_name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True, null=True, blank=True)
    category_image = models.ImageField(upload_to='categories/', null=True, blank=True, validators=[validate_image_size])

    def save(self, *args, **kwargs):
        self.slug = unique_slug(self, self.category_name)
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'category'
        verbose_name = 'category'    

    def __str__(self):
        return self.category_name
        

class products(models.Model):
    uid = models.UUIDField(primary_key=True , editable=False , default=uuid.uuid4)
    product_name = models.CharField( max_length=100)
    slug = models.SlugField(unique=True, null=True, blank=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    price = models.IntegerField()
    product_description = models.TextField()
    created_date = models.DateTimeField(auto_now_add=True)


    
    def save(self, *args, **kwargs):
        self.slug = unique_slug(self, self.product_name)
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'products'
        verbose_name = 'products'    

    def __str__(self):
        return self.product_name


class productImages(models.Model):
    product = models.ForeignKey("products",on_delete=models.CASCADE, related_name='product_images')
    image = models.ImageField(upload_to='products/', validators=[validate_image_size])


class ProductVariant(models.Model):
    uid = models.UUIDField(primary_key=True, editable=False, default=uuid.uuid4)
    SIZE_CHOICES = [
        ('S', 'Small'),
        ('M', 'Medium'),
        ('L', 'Large'),
        ('XL', 'Extra Large'),
    ]
    COLOR_CHOICES = [
        ('red', 'Red'),
        ('blue', 'Blue'),
        ('green', 'Green'),
        ('black', 'Black'),
    ]
    product = models.ForeignKey('products', on_delete=models.CASCADE, related_name='variants')
    size = models.CharField(max_length=2, choices=SIZE_CHOICES)
    color = models.CharField(max_length=20, choices=COLOR_CHOICES)
    stock = models.IntegerField()
    price_adjustment = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['product', 'size', 'color'], name='unique_variant_per_product'),
            models.CheckConstraint(condition=models.Q(stock__gte=0), name='variant_stock_not_negative'),
        ]

    @property
    def unit_price(self):
        """Selling price of this variant: product price plus the variant's adjustment."""
        return Decimal(self.product.price) + Decimal(self.price_adjustment)

    def __str__(self):
        return f"{self.product.product_name} - {self.size} - {self.color}"