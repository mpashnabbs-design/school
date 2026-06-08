from django import forms

from games.models import GameTheme


class GameCreateForm(forms.Form):
    title = forms.CharField(
        label='عنوان بازی',
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'input input-bordered w-full'}),
    )
    theme = forms.ChoiceField(
        label='تم بازی',
        choices=GameTheme.choices,
        widget=forms.Select(attrs={'class': 'select select-bordered w-full'}),
    )
    publish = forms.BooleanField(
        label='انتشار برای دانش‌آموزان',
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'checkbox'}),
    )
