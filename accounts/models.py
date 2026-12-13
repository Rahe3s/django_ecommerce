from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
import uuid


class UserDetailsManager(BaseUserManager):
    """
    Manager for a user model that logs in with a phone number instead of a
    username. Makes `python manage.py createsuperuser` work.
    """
    use_in_migrations = True

    def _create_user(self, phone, password, **extra_fields):
        if not phone:
            raise ValueError('A phone number is required.')
        email = extra_fields.pop('email', None)
        user = self.model(phone=phone, email=self.normalize_email(email) if email else None, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(phone, password, **extra_fields)

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields.get('is_staff') is not True or extra_fields.get('is_superuser') is not True:
            raise ValueError('A superuser must have is_staff=True and is_superuser=True.')
        return self._create_user(phone, password, **extra_fields)


class User_Details(AbstractUser):
    uid = models.UUIDField(primary_key=True , editable=False , default=uuid.uuid4)
    username = None
    email = models.EmailField(unique=True, max_length=255, null=True, blank=True)
    phone = models.CharField(max_length=15, unique=True)
    address = models.TextField(blank=True, null=True)

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = []

    objects = UserDetailsManager()

    class Meta:
        db_table = 'user_profile'
        verbose_name = 'user profile'

    def __str__(self):
        return self.first_name or self.phone
