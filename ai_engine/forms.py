from django import forms
from django.conf import settings

from accounts.access import get_actor_school, teacher_can_access_classroom, teacher_can_access_study_field
from ai_engine.models import ExtractedQuestion, Textbook
from ai_engine.permissions import (
    get_allowed_classrooms,
    get_allowed_grades,
    get_allowed_study_fields,
)
from schools.models import ClassRoom, Grade, SchoolType, StudyField


class TextbookUploadForm(forms.ModelForm):
    class Meta:
        model = Textbook
        fields = ('title', 'grade', 'classroom', 'study_field', 'pdf_file')
        widgets = {
            'title': forms.TextInput(attrs={'class': 'input input-bordered w-full', 'placeholder': 'مثلاً ریاضی فصل ۱'}),
            'grade': forms.Select(attrs={'class': 'select select-bordered w-full'}),
            'classroom': forms.Select(attrs={'class': 'select select-bordered w-full'}),
            'study_field': forms.Select(attrs={'class': 'select select-bordered w-full'}),
            'pdf_file': forms.ClearableFileInput(attrs={
                'class': 'file-input file-input-bordered w-full',
                'accept': '.pdf,application/pdf',
            }),
        }
        labels = {
            'title': 'عنوان',
            'grade': 'پایه',
            'classroom': 'کلاس',
            'study_field': 'رشته',
            'pdf_file': 'فایل PDF',
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        self.school = get_actor_school(user)
        super().__init__(*args, **kwargs)

        self.fields['grade'].queryset = get_allowed_grades(user)
        max_mb = settings.TEXTBOOK_PDF_MAX_MB
        self.fields['pdf_file'].help_text = f'حداکثر {max_mb} مگابایت — فقط PDF'

        if not self.school:
            self.fields.pop('classroom', None)
            self.fields.pop('study_field', None)
            return

        if self.school.school_type == SchoolType.ELEMENTARY:
            self.fields.pop('study_field', None)
            self.fields['classroom'].queryset = get_allowed_classrooms(user)
            self.fields['classroom'].required = True
        elif self.school.school_type == SchoolType.HIGH_SCHOOL:
            self.fields.pop('classroom', None)
            self.fields['study_field'].queryset = get_allowed_study_fields(user)
            self.fields['study_field'].required = True
        else:
            self.fields.pop('classroom', None)
            self.fields.pop('study_field', None)

    def clean_pdf_file(self):
        pdf = self.cleaned_data.get('pdf_file')
        if not pdf:
            return pdf
        if pdf.content_type not in {'application/pdf', 'application/x-pdf'}:
            name = (pdf.name or '').lower()
            if not name.endswith('.pdf'):
                raise forms.ValidationError('فقط فایل PDF مجاز است.')
        max_bytes = settings.TEXTBOOK_PDF_MAX_MB * 1024 * 1024
        if pdf.size > max_bytes:
            raise forms.ValidationError(
                f'حداکثر حجم فایل {settings.TEXTBOOK_PDF_MAX_MB} مگابایت است.'
            )
        return pdf

    def clean(self):
        cleaned = super().clean()
        grade = cleaned.get('grade')
        classroom = cleaned.get('classroom')
        study_field = cleaned.get('study_field')

        if grade and classroom and classroom.grade_id != grade.id:
            self.add_error('classroom', 'کلاس با پایه انتخاب‌شده هم‌خوانی ندارد.')

        if grade and study_field and study_field.grade_id != grade.id:
            self.add_error('study_field', 'رشته با پایه انتخاب‌شده هم‌خوانی ندارد.')

        if self.user and classroom and not teacher_can_access_classroom(self.user, classroom):
            self.add_error('classroom', 'این کلاس به شما assign نشده است.')

        if self.user and study_field and not teacher_can_access_study_field(self.user, study_field):
            self.add_error('study_field', 'این رشته به شما assign نشده است.')

        if self.school:
            if self.school.school_type == SchoolType.ELEMENTARY and not classroom:
                self.add_error('classroom', 'انتخاب کلاس الزامی است.')
            if self.school.school_type == SchoolType.HIGH_SCHOOL and not study_field:
                self.add_error('study_field', 'انتخاب رشته الزامی است.')

        return cleaned


class TextbookExtractForm(forms.Form):
    max_questions = forms.IntegerField(
        min_value=1,
        max_value=50,
        initial=5,
        label='تعداد سوال',
        help_text='مثلاً ۵ — AI فقط بر اساس متن PDF تا این تعداد سوال می‌سازد.',
        widget=forms.NumberInput(attrs={
            'class': 'input input-bordered w-24',
            'min': 1,
            'max': 50,
            'placeholder': '5',
        }),
    )
    target_difficulty = forms.TypedChoiceField(
        choices=[(1, '۱ — آسان'), (2, '۲ — متوسط'), (3, '۳ — سخت')],
        coerce=int,
        label='سختی هدف',
        widget=forms.Select(attrs={'class': 'select select-bordered w-40'}),
    )

    def __init__(self, *args, textbook=None, **kwargs):
        super().__init__(*args, **kwargs)
        if textbook is not None and not self.is_bound:
            self.fields['max_questions'].initial = textbook.extract_max_questions or 5
            self.fields['target_difficulty'].initial = textbook.extract_target_difficulty or 2

    def clean_max_questions(self):
        value = self.cleaned_data.get('max_questions')
        if value is None:
            return 5
        return max(1, min(50, int(value)))

    def clean_target_difficulty(self):
        value = self.cleaned_data.get('target_difficulty')
        if value is None:
            return 2
        return max(1, min(3, int(value)))


        return max(1, min(3, int(value)))


class TextbookArchiveUploadForm(forms.ModelForm):
    """آپلود PDF به آرشیو مدرسه — یک‌بار برای همه معلمان."""

    class Meta:
        model = Textbook
        fields = ('title', 'grade', 'pdf_file')
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'input input-bordered w-full',
                'placeholder': 'مثلاً ریاضی پایه سوم — فصل ۱',
            }),
            'grade': forms.Select(attrs={'class': 'select select-bordered w-full'}),
            'pdf_file': forms.ClearableFileInput(attrs={
                'class': 'file-input file-input-bordered w-full',
                'accept': '.pdf,application/pdf',
            }),
        }
        labels = {
            'title': 'عنوان',
            'grade': 'پایه',
            'pdf_file': 'فایل PDF',
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields['grade'].queryset = get_allowed_grades(user)
        max_mb = settings.TEXTBOOK_PDF_MAX_MB
        self.fields['pdf_file'].help_text = f'حداکثر {max_mb} مگابایت — در آرشیو ذخیره می‌شود'

    def clean_pdf_file(self):
        pdf = self.cleaned_data.get('pdf_file')
        if not pdf:
            raise forms.ValidationError('فایل PDF الزامی است.')
        max_bytes = settings.TEXTBOOK_PDF_MAX_MB * 1024 * 1024
        if pdf.size > max_bytes:
            raise forms.ValidationError(
                f'حداکثر حجم فایل {settings.TEXTBOOK_PDF_MAX_MB} مگابایت است.'
            )
        return pdf


class TextbookAdoptForm(forms.Form):
    grade = forms.ModelChoiceField(
        queryset=Grade.objects.none(),
        label='پایه',
        widget=forms.Select(attrs={'class': 'select select-bordered w-full'}),
    )
    classroom = forms.ModelChoiceField(
        queryset=ClassRoom.objects.none(),
        required=False,
        label='کلاس',
        widget=forms.Select(attrs={'class': 'select select-bordered w-full'}),
    )
    study_field = forms.ModelChoiceField(
        queryset=StudyField.objects.none(),
        required=False,
        label='رشته',
        widget=forms.Select(attrs={'class': 'select select-bordered w-full'}),
    )

    def __init__(self, *args, archive=None, user=None, **kwargs):
        self.archive = archive
        self.user = user
        self.school = get_actor_school(user) if user else None
        super().__init__(*args, **kwargs)
        self.fields['grade'].queryset = get_allowed_grades(user)
        if archive and not self.is_bound:
            self.fields['grade'].initial = archive.grade_id
        if self.school and self.school.school_type == SchoolType.ELEMENTARY:
            self.fields.pop('study_field', None)
            self.fields['classroom'].queryset = get_allowed_classrooms(user)
            self.fields['classroom'].required = True
        elif self.school and self.school.school_type == SchoolType.HIGH_SCHOOL:
            self.fields.pop('classroom', None)
            self.fields['study_field'].queryset = get_allowed_study_fields(user)
            self.fields['study_field'].required = True
        else:
            self.fields.pop('classroom', None)
            self.fields.pop('study_field', None)

    def clean(self):
        cleaned = super().clean()
        grade = cleaned.get('grade')
        classroom = cleaned.get('classroom')
        study_field = cleaned.get('study_field')
        if self.archive and grade and grade.id != self.archive.grade_id:
            self.add_error('grade', 'پایه باید با کتاب آرشیو هم‌خوان باشد.')
        if grade and classroom and classroom.grade_id != grade.id:
            self.add_error('classroom', 'کلاس با پایه هم‌خوانی ندارد.')
        if grade and study_field and study_field.grade_id != grade.id:
            self.add_error('study_field', 'رشته با پایه هم‌خوانی ندارد.')
        return cleaned


class QuestionBankExtractForm(forms.Form):
    textbook = forms.ModelChoiceField(
        queryset=Textbook.objects.none(),
        label='کتاب PDF',
        widget=forms.Select(attrs={'class': 'select select-bordered w-full max-w-md'}),
    )
    max_questions = forms.IntegerField(
        min_value=1,
        max_value=50,
        initial=5,
        label='تعداد سوال',
        widget=forms.NumberInput(attrs={
            'class': 'input input-bordered w-24',
            'min': 1,
            'max': 50,
            'placeholder': '5',
        }),
    )
    target_difficulty = forms.TypedChoiceField(
        choices=[(1, '۱ — آسان'), (2, '۲ — متوسط'), (3, '۳ — سخت')],
        coerce=int,
        initial=2,
        label='سختی هدف',
        widget=forms.Select(attrs={'class': 'select select-bordered w-40'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from ai_engine.permissions import get_textbook_queryset
        if user:
            qs = get_textbook_queryset(user).order_by('-created_at')
            self.fields['textbook'].queryset = qs
            first = qs.first()
            if first and not self.is_bound:
                self.fields['textbook'].initial = first.pk
                self.fields['max_questions'].initial = first.extract_max_questions or 5
                self.fields['target_difficulty'].initial = first.extract_target_difficulty or 2


class ExtractedQuestionForm(forms.ModelForm):
    class Meta:
        model = ExtractedQuestion
        fields = ('text', 'answer', 'difficulty', 'topic')
        widgets = {
            'text': forms.Textarea(attrs={'class': 'textarea textarea-bordered w-full', 'rows': 2}),
            'answer': forms.TextInput(attrs={'class': 'input input-bordered w-full'}),
            'difficulty': forms.NumberInput(attrs={'class': 'input input-bordered w-20', 'min': 1, 'max': 3}),
            'topic': forms.TextInput(attrs={'class': 'input input-bordered w-full'}),
        }
        labels = {
            'text': 'سوال',
            'answer': 'پاسخ',
            'difficulty': 'سختی',
            'topic': 'موضوع',
        }

    def clean_difficulty(self):
        value = self.cleaned_data.get('difficulty')
        if value is None:
            return 1
        return max(1, min(3, int(value)))


class QuestionBankFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label='جستجو',
        widget=forms.TextInput(attrs={
            'class': 'input input-bordered w-full',
            'placeholder': 'متن سوال یا پاسخ…',
        }),
    )
    status = forms.ChoiceField(
        required=False,
        label='وضعیت',
        choices=[
            ('', 'همه'),
            ('pending', 'در انتظار'),
            ('approved', 'تأیید شده'),
            ('rejected', 'رد شده'),
        ],
        widget=forms.Select(attrs={'class': 'select select-bordered w-full'}),
    )
    topic = forms.CharField(
        required=False,
        label='موضوع',
        widget=forms.TextInput(attrs={
            'class': 'input input-bordered w-full',
            'placeholder': 'مثلاً جمع',
        }),
    )
    difficulty = forms.ChoiceField(
        required=False,
        label='سختی',
        choices=[('', 'همه'), ('1', '۱'), ('2', '۲'), ('3', '۳')],
        widget=forms.Select(attrs={'class': 'select select-bordered w-full'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

