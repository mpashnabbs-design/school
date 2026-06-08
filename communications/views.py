from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.access import teacher_can_access_student
from accounts.decorators import role_required
from accounts.models import ParentChild, UserRole
from communications.models import ParentComment
from schools.models import TeacherAssignment


def _find_teacher_for_student(student):
    if student.classroom_id:
        assignment = TeacherAssignment.objects.filter(
            classroom=student.classroom,
        ).select_related('teacher').first()
        return assignment.teacher if assignment else None

    if student.study_field_id:
        assignment = TeacherAssignment.objects.filter(
            study_field=student.study_field,
        ).select_related('teacher').first()
        return assignment.teacher if assignment else None

    return None


@login_required
@role_required(UserRole.PARENT)
def send_comment(request):
    children = request.user.children.select_related(
        'classroom', 'classroom__grade', 'grade', 'study_field',
    )

    if request.method == 'POST':
        student_id = request.POST.get('student_id')
        body = request.POST.get('body', '').strip()
        link = get_object_or_404(ParentChild, parent=request.user, student_id=student_id)
        student = link.student

        if not body:
            messages.error(request, 'متن پیام خالی است.')
            return redirect('communications:send_comment')

        teacher = _find_teacher_for_student(student)
        if not teacher:
            messages.error(request, 'معلمی برای این دانش‌آموز ثبت نشده است.')
            return redirect('communications:send_comment')

        if not teacher_can_access_student(teacher, student):
            messages.error(request, 'معلم assign‌شده با این دانش‌آموز هم‌خوانی ندارد.')
            return redirect('communications:send_comment')

        ParentComment.objects.create(
            parent=request.user,
            teacher=teacher,
            student=student,
            classroom=student.classroom,
            study_field=student.study_field,
            body=body,
        )
        messages.success(request, 'پیام شما برای معلم ارسال شد.')
        return redirect('accounts:dashboard_parent')

    return render(request, 'communications/send_comment.html', {'children': children})
