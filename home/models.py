from django.db import models
import uuid
from product.validators import validate_image_size

class Banner(models.Model):
    uid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='banners/', blank=True, null=True, validators=[validate_image_size])
    position = models.CharField(max_length=20, choices=[('homepage', 'homepage'), 
                                                             ('shoppage', 'shoppage'), 
                                                             ('productpage', 'productpage'),
                                                             ])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class ContactMessage(models.Model):
    """A message sent from the Contact Us page. Read them in Django admin."""
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100, blank=True)
    email = models.EmailField()
    message = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.first_name} <{self.email}>"
