from django import forms
from django.conf import settings

from shop.models import phone_validator, pin_validator


class CheckoutForm(forms.Form):
    address = forms.CharField(
        label='Delivery address', max_length=500,
        widget=forms.Textarea(attrs={'rows': 3, 'autocomplete': 'street-address'}))
    phone = forms.CharField(
        label='Mobile number', validators=[phone_validator],
        widget=forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'tel-national', 'maxlength': 10}))
    pin = forms.CharField(
        label='PIN code', validators=[pin_validator],
        widget=forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'postal-code', 'maxlength': 6}))
    method = forms.ChoiceField(
        label='Payment', initial='online', widget=forms.RadioSelect,
        choices=[('online', 'Pay online (UPI, card, net banking)'), ('cod', 'Cash on delivery')])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.COD_ENABLED:
            self.fields['method'].choices = self.fields['method'].choices[:1]
