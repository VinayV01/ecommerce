from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from shop.models import Category, ContactMessage, Product, Profile, Review


class RegisterForm(UserCreationForm):
    email = forms.EmailField()
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150, required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('first_name', 'last_name', 'email', 'username')


class UserForm(forms.ModelForm):
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('address', 'phone', 'pin')
        labels = {'address': 'Delivery address', 'phone': 'Mobile number', 'pin': 'PIN code'}
        widgets = {'address': forms.Textarea(attrs={'rows': 3})}


class ReviewForm(forms.ModelForm):
    rating = forms.TypedChoiceField(
        coerce=int, label='Your rating',
        choices=[(5, '5 - Excellent'), (4, '4 - Good'), (3, '3 - Okay'), (2, '2 - Poor'), (1, '1 - Bad')])

    class Meta:
        model = Review
        fields = ('rating', 'text')
        labels = {'text': 'Your review'}
        widgets = {'text': forms.Textarea(attrs={'rows': 3})}


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ('name', 'email', 'message')
        widgets = {'message': forms.Textarea(attrs={'rows': 5})}


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ('name', 'image', 'desc')
        labels = {'desc': 'Description'}
        widgets = {'desc': forms.Textarea(attrs={'rows': 4}), 'image': forms.FileInput}


class ProductForm(forms.ModelForm):
    price = forms.IntegerField(min_value=1, label='Price (₹)')
    stock = forms.IntegerField(min_value=0, label='Units in stock')

    class Meta:
        model = Product
        fields = ('name', 'category', 'price', 'stock', 'image', 'desc', 'available')
        labels = {'desc': 'Description', 'available': 'Show in shop'}
        widgets = {'desc': forms.Textarea(attrs={'rows': 4}), 'image': forms.FileInput}


class StockForm(forms.ModelForm):
    stock = forms.IntegerField(min_value=0, label='Units in stock')

    class Meta:
        model = Product
        fields = ('stock',)
