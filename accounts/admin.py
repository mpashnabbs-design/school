from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm

from accounts.forms_admin import SchoolUserAddForm, SchoolUserChangeForm
from accounts.models import ParentChild, User, UserRole
from accounts.parent_auth import sync_parent_credentials
from accounts.user_auth import apply_role_credentials
from schools.models import ClassRoom, Grade, School, StudyField, TeacherAssignment

admin.site.unregister(Group)


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = SchoolUserChangeForm
    add_form = SchoolUserAddForm
    change_password_form = AdminPasswordChangeForm
    list_display = ('username', 'first_name', 'last_name', 'role', 'national_id', 'is_active')
    list_filter = ('role', 'school', 'is_active')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('School-Ai', {
            'fields': ('role', 'national_id', 'school', 'classroom', 'grade', 'study_field'),
        }),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('role', 'national_id', 'first_name', 'last_name', 'password1', 'password2'),
        }),
        ('School-Ai', {
            'fields': ('school', 'classroom', 'grade', 'study_field'),
        }),
    )

    def save_model(self, request, obj, form, change):
        apply_role_credentials(obj)
        super().save_model(request, obj, form, change)
        if obj.role == UserRole.PARENT:
            sync_parent_credentials(obj)


@admin.register(ParentChild)
class ParentChildAdmin(ModelAdmin):
    list_display = ('parent', 'student')

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        sync_parent_credentials(obj.parent)


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass


@admin.register(School)
class SchoolAdmin(ModelAdmin):
    list_display = ('name', 'school_type', 'created_at')
    list_filter = ('school_type',)


@admin.register(Grade)
class GradeAdmin(ModelAdmin):
    list_display = ('school', 'title', 'level')


@admin.register(ClassRoom)
class ClassRoomAdmin(ModelAdmin):
    list_display = ('grade', 'section')


@admin.register(StudyField)
class StudyFieldAdmin(ModelAdmin):
    list_display = ('grade', 'name')


@admin.register(TeacherAssignment)
class TeacherAssignmentAdmin(ModelAdmin):
    list_display = ('teacher', 'classroom', 'study_field')
