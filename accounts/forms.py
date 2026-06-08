from django import forms
from django.contrib.auth.forms import AuthenticationForm

from accounts.utils import normalize_national_id, to_ascii_digits


class NationalIDLoginForm(AuthenticationForm):
    username = forms.CharField(
        label='نام کاربری',
        widget=forms.TextInput(attrs={
            'class': 'input input-bordered w-full',
            'autocomplete': 'username',
            'inputmode': 'numeric',
        }),
    )
    password = forms.CharField(
        label='رمز عبور',
        widget=forms.PasswordInput(attrs={
            'class': 'input input-bordered w-full',
            'autocomplete': 'current-password',
        }),
    )

    error_messages = {
        'invalid_login': 'نام کاربری یا رمز عبور اشتباه است.',
        'inactive': 'این حساب غیرفعال است.',
    }

    def clean_username(self):
        value = to_ascii_digits(self.cleaned_data['username']).strip()
        if value.isdigit() and len(value) <= 10:
            return normalize_national_id(value)
        return value

    def clean_password(self):
        value = to_ascii_digits(self.cleaned_data['password']).strip()
        if value.isdigit() and len(value) <= 10:
            return normalize_national_id(value)
        return value
