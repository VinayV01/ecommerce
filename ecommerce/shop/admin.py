from django.contrib import admin

from shop.models import Category, ContactMessage, Product, Profile, Review, Subscriber, Wish

admin.site.register([Category, Product, Profile, Review, Wish, ContactMessage, Subscriber])
