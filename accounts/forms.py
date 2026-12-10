from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import User_Details


class LoginForms(forms.Form):
    phone = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone number' ,'autocomplete': 'off'}),
        max_length=15
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password', 'autocomplete': 'new-password'})
    )


class regForms(forms.ModelForm):

    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm password', 'autocomplete': 'new-password'}),
        label="Confirm Password"
    )

    class Meta:
        model = User_Details
        fields = ['first_name', 'last_name', 'phone', 'email', 'password']

        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name','autocomplete': 'off'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name','autocomplete': 'off'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone number','autocomplete': 'off'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email','autocomplete': 'off'}),
            'password': forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password', 'autocomplete': 'new-password'}),
        }

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        if not phone.isdigit() or len(phone) != 10:
            raise forms.ValidationError("Enter a 10-digit phone number.")
        return phone

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError("Passwords do not match.")

        if password:
            # Run the AUTH_PASSWORD_VALIDATORS from settings (length, common
            # passwords, all-numeric, similarity to the user's details).
            candidate = User_Details(
                first_name=cleaned_data.get('first_name', ''),
                last_name=cleaned_data.get('last_name', ''),
                phone=cleaned_data.get('phone', ''),
                email=cleaned_data.get('email'),
            )
            try:
                validate_password(password, user=candidate)
            except forms.ValidationError as e:
                self.add_error('password', e)

        return cleaned_data
