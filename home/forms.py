from django import forms
from .models import Banner, ContactMessage


class BannerForms(forms.ModelForm):
    class Meta:
        model = Banner
        fields = ['title','description','position','image']


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['first_name', 'last_name', 'email', 'message']
