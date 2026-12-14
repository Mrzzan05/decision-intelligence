from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from accounts.models import UserPreference

User = get_user_model()


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label="Email Address",
        help_text="Required. You will use this email address to sign in.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email", "username", "first_name", "last_name")


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={"autofocus": True}),
    )


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "username")


class UserPreferenceForm(forms.ModelForm):
    class Meta:
        model = UserPreference
        fields = ("preferred_category", "default_budget", "theme_mode")
        labels = {
            "default_budget": "Default Budget (USD)",
        }
        widgets = {
            "default_budget": forms.NumberInput(
                attrs={"min": 0, "step": "0.01", "placeholder": "1500"}
            ),
        }


