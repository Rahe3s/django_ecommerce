from django import forms
from accounts.models import User_Details


class EditProfileForm(forms.ModelForm):
    # The phone number is the login identifier, so it is deliberately not
    # editable here (a read-only HTML attribute alone can be bypassed).
    class Meta:
        model = User_Details
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'placeholder': 'Enter your first name'}),
            'last_name': forms.TextInput(attrs={'placeholder': 'Enter your last name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'Enter your email'}),
        }
