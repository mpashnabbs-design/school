from django import forms
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from accounts.models import User, UserRole
from accounts.national_id import is_national_id_format
from accounts.user_auth import SYNC_ROLES, apply_role_credentials
from accounts.utils import normalize_national_id


class SchoolUserAddForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'role', 'national_id')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].required = False
        self.fields['username'].help_text = 'خودکار از کد ملی پر می‌شود.'
        self.fields['password1'].required = False
        self.fields['password2'].required = False
        self.fields['password1'].help_text = 'خودکار = کد ملی (نیازی به وارد کردن نیست)'
        self.fields['password2'].help_text = ''

    def clean_password1(self):
        role = self.data.get('role')
        national_id = normalize_national_id(self.data.get('national_id') or '')
        if role in SYNC_ROLES:
            if not is_national_id_format(national_id):
                raise forms.ValidationError('کد ملی ۱۰ رقمی وارد کنید.')
            return national_id
        return super().clean_password1()

    def clean_password2(self):
        if self.data.get('role') in SYNC_ROLES:
            return self.cleaned_data.get('password1')
        return super().clean_password2()

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get('role')
        national_id = normalize_national_id(cleaned.get('national_id') or '')

        if role in SYNC_ROLES:
            cleaned['username'] = national_id
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        apply_role_credentials(user)
        if commit:
            user.save()
        return user


class SchoolUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = '__all__'

    def save(self, commit=True):
        user = super().save(commit=False)
        apply_role_credentials(user)
        if commit:
            user.save()
        return user
