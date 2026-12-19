from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Avg, Count

phone_validator = RegexValidator(r'^[6-9][0-9]{9}$', 'Enter a 10-digit mobile number.')
pin_validator = RegexValidator(r'^[1-9][0-9]{5}$', 'Enter a 6-digit PIN code.')


class Category(models.Model):
    name = models.CharField(max_length=30)
    desc = models.TextField()
    image = models.ImageField(upload_to="categories")

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def with_ratings(self):
        return self.annotate(rating=Avg('reviews__rating'), rating_count=Count('reviews'))

    def visible(self):
        return self.filter(available=True)


class Product(models.Model):
    name = models.CharField(max_length=20)
    image = models.ImageField(upload_to="products")
    desc = models.TextField()
    price = models.IntegerField()
    stock = models.IntegerField()
    available = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    category = models.ForeignKey(Category, on_delete=models.CASCADE)

    objects = ProductQuerySet.as_manager()

    def __str__(self):
        return self.name

    @property
    def in_stock(self):
        return self.available and self.stock > 0


class Profile(models.Model):
    """Delivery details remembered for the next checkout."""
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    address = models.TextField(blank=True, max_length=500)
    phone = models.CharField(max_length=10, blank=True, validators=[phone_validator])
    pin = models.CharField(max_length=6, blank=True, validators=[pin_validator])

    def __str__(self):
        return self.user.username


class Wish(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    added = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'wishes'
        constraints = [models.UniqueConstraint(fields=['user', 'product'], name='one_wish_per_product')]

    def __str__(self):
        return f'{self.user}: {self.product}'


class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(blank=True, max_length=1000)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']
        constraints = [models.UniqueConstraint(fields=['user', 'product'], name='one_review_per_product')]

    def __str__(self):
        return f'{self.product}: {self.rating}/5'


class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    message = models.TextField(max_length=2000)
    created = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)

    class Meta:
        ordering = ['handled', '-created']

    def __str__(self):
        return f'{self.name} ({self.created:%d %b %Y})'


class Subscriber(models.Model):
    """Someone who asked for shop news by email."""
    email = models.EmailField(unique=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return self.email
