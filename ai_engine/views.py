from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponseForbidden, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

import json

from accounts.access import get_actor_school
from accounts.teacher_context import get_teacher_portal_context
from ai_engine.forms import (
    ExtractedQuestionForm,
    QuestionBankExtractForm,
    QuestionBankFilterForm,
    TextbookAdoptForm,
    TextbookArchiveUploadForm,
    TextbookExtractForm,
    TextbookUploadForm,
)
from ai_engine.models import ExtractedQuestion, QuestionStatus, Textbook, TextbookStatus
from ai_engine.permissions import (
    get_allowed_classrooms,
    get_allowed_study_fields,
    get_question_queryset,
    get_school_archive_queryset,
    get_textbook_queryset,
    user_can_access_question,
    user_can_access_textbook,
    user_can_manage_archive,
    user_can_manage_textbooks,
)
from ai_engine.services.archive import adopt_textbook_from_archive
from ai_engine.services.ai_check import is_ai_configured, is_puter_browser_mode
from ai_engine.services.extraction import recover_stuck_extraction, start_textbook_extraction
from ai_engine.services.extraction_save import fail_textbook_extraction, save_extraction_results
from ai_engine.services.puter_browser import build_puter_extraction_config
from ai_engine.services.textbook_counts import (
    annotate_textbook_counts,
    refresh_textbook_question_count,
)
from schools.models import SchoolType


def _get_textbook_or_404(request, pk) -> Textbook:
    if not user_can_manage_textbooks(request.user):
        raise Http404
    textbook = (
        get_textbook_queryset(request.user).filter(pk=pk).first()
        or get_school_archive_queryset(request.user).filter(pk=pk).first()
    )
    if not textbook or not user_can_access_textbook(request.user, textbook):
        raise Http404
    return textbook


def _get_question_or_404(textbook: Textbook, question_pk: int) -> ExtractedQuestion:
    return get_object_or_404(textbook.content_source.questions, pk=question_pk)


def _question_redirect(request, textbook: Textbook):
    if request.POST.get('next') == 'bank' or request.GET.get('next') == 'bank':
        query = request.POST.get('bank_query') or request.GET.get('bank_query', '')
        url = reverse('ai_engine:question_bank')
        if query:
            return redirect(f'{url}?{query}')
        return redirect(url)
    return redirect('ai_engine:textbook_detail', pk=textbook.pk)


def _apply_question_bank_filters(qs, form: QuestionBankFilterForm):
    if not form.is_valid():
        return qs
    data = form.cleaned_data
    if data.get('q'):
        term = data['q']
        qs = qs.filter(Q(text__icontains=term) | Q(answer__icontains=term))
    if data.get('status'):
        qs = qs.filter(status=data['status'])
    if data.get('topic'):
        qs = qs.filter(topic__icontains=data['topic'])
    if data.get('difficulty'):
        qs = qs.filter(difficulty=int(data['difficulty']))
    return qs


def _question_bank_stats(qs):
    row = qs.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status=QuestionStatus.PENDING)),
        approved=Count('id', filter=Q(status=QuestionStatus.APPROVED)),
        rejected=Count('id', filter=Q(status=QuestionStatus.REJECTED)),
    )
    return {
        'total': row['total'] or 0,
        'pending': row['pending'] or 0,
        'approved': row['approved'] or 0,
        'rejected': row['rejected'] or 0,
    }


def _refresh_stale_extractions(textbooks):
    refreshed = []
    for book in textbooks:
        refreshed.append(_maybe_fail_stale_extraction(book))
    return refreshed


@login_required
def textbook_list(request):
    if not user_can_manage_textbooks(request.user):
        return HttpResponseForbidden('دسترسی ندارید.')

    textbooks = _refresh_stale_extractions(
        list(annotate_textbook_counts(get_textbook_queryset(request.user)))
    )
    form = TextbookUploadForm(user=request.user)

    if request.method == 'POST':
        form = TextbookUploadForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            school = get_actor_school(request.user)
            if not school:
                messages.error(request, 'مدرسه‌ای برای حساب شما تعریف نشده است.')
            else:
                textbook = form.save(commit=False)
                textbook.teacher = request.user
                textbook.school = school
                textbook.status = TextbookStatus.UPLOADED
                textbook.save()
                messages.success(request, f'«{textbook.title}» آپلود شد.')
                return redirect('ai_engine:textbook_detail', pk=textbook.pk)

    ctx = get_teacher_portal_context(request.user)
    school = get_actor_school(request.user)
    return render(request, 'ai_engine/textbook_list.html', {
        'textbooks': textbooks,
        'form': form,
        'school': school,
        'is_elementary': school and school.school_type == SchoolType.ELEMENTARY,
        'is_high_school': school and school.school_type == SchoolType.HIGH_SCHOOL,
        'ai_configured': is_ai_configured(),
        **ctx,
    })


def _maybe_fail_stale_extraction(textbook: Textbook) -> Textbook:
    source = recover_stuck_extraction(textbook.content_source)
    if source.status != TextbookStatus.EXTRACTING:
        textbook.refresh_from_db()
        return textbook
    if source.is_extract_stale:
        source.status = TextbookStatus.FAILED
        source.error_message = (
            'استخراج متوقف شد (بیش از ۱۰ دقیقه). '
            'صفحه را رفرش کنید یا دوباره استخراج بزنید.'
        )
        source.celery_task_id = ''
        source.save(update_fields=['status', 'error_message', 'celery_task_id', 'updated_at'])
        Textbook.objects.filter(archive_source=source).update(
            status=TextbookStatus.FAILED,
            error_message=source.error_message,
        )
    textbook.refresh_from_db()
    return textbook


@login_required
def textbook_archive(request):
    if not user_can_manage_textbooks(request.user):
        return HttpResponseForbidden('دسترسی ندارید.')

    archive_books = list(
        annotate_textbook_counts(get_school_archive_queryset(request.user))
    )
    can_upload = user_can_manage_archive(request.user)
    upload_form = TextbookArchiveUploadForm(user=request.user) if can_upload else None

    if can_upload and request.method == 'POST':
        upload_form = TextbookArchiveUploadForm(
            request.POST, request.FILES, user=request.user,
        )
        if upload_form.is_valid():
            school = get_actor_school(request.user)
            if not school:
                messages.error(request, 'مدرسه‌ای برای حساب شما تعریف نشده است.')
            else:
                entry = upload_form.save(commit=False)
                entry.teacher = request.user
                entry.school = school
                entry.is_archive = True
                entry.status = TextbookStatus.UPLOADED
                entry.save()
                messages.success(
                    request,
                    f'«{entry.title}» به آرشیو مدرسه اضافه شد — یک‌بار استخراج کنید.',
                )
                return redirect('ai_engine:textbook_detail', pk=entry.pk)

    adopted_ids = set(
        get_textbook_queryset(request.user)
        .filter(archive_source_id__isnull=False)
        .values_list('archive_source_id', flat=True)
    )

    return render(request, 'ai_engine/textbook_archive.html', {
        'archive_books': archive_books,
        'upload_form': upload_form,
        'can_upload': can_upload,
        'adopted_ids': adopted_ids,
        'ai_configured': is_ai_configured(),
        **get_teacher_portal_context(request.user),
    })


@login_required
def textbook_adopt(request, pk):
    if request.method != 'POST':
        return redirect('ai_engine:textbook_archive')

    archive = get_object_or_404(get_school_archive_queryset(request.user), pk=pk)
    school = get_actor_school(request.user)
    classroom = None
    study_field = None

    if request.POST.get('grade') or request.POST.get('classroom') or request.POST.get('study_field'):
        form = TextbookAdoptForm(request.POST, archive=archive, user=request.user)
        if not form.is_valid():
            messages.error(request, 'اطلاعات کلاس/پایه نامعتبر است.')
            return redirect('ai_engine:textbook_archive')
        classroom = form.cleaned_data.get('classroom')
        study_field = form.cleaned_data.get('study_field')
    elif school and school.school_type == SchoolType.ELEMENTARY:
        classroom = get_allowed_classrooms(request.user, archive.grade).first()
        if not classroom:
            messages.error(request, 'کلاسی به شما assign نشده — از Admin درخواست کنید.')
            return redirect('ai_engine:textbook_archive')
    elif school and school.school_type == SchoolType.HIGH_SCHOOL:
        study_field = get_allowed_study_fields(request.user, archive.grade).first()
        if not study_field:
            messages.error(request, 'رشته‌ای به شما assign نشده — از Admin درخواست کنید.')
            return redirect('ai_engine:textbook_archive')

    copy = adopt_textbook_from_archive(
        archive,
        teacher=request.user,
        classroom=classroom,
        study_field=study_field,
    )
    messages.success(request, f'«{archive.title}» به کتاب‌های شما اضافه شد.')
    return redirect('ai_engine:textbook_detail', pk=copy.pk)


@login_required
def textbook_detail(request, pk):
    textbook = _get_textbook_or_404(request, pk)
    textbook = _maybe_fail_stale_extraction(textbook)
    source = textbook.content_source
    questions = source.questions.all()
    stats = textbook.question_stats()
    extract_form = TextbookExtractForm(textbook=source)
    return render(request, 'ai_engine/textbook_detail.html', {
        'textbook': textbook,
        'source': source,
        'questions': questions,
        'total_count': stats['total'],
        'approved_count': stats['approved'],
        'pending_count': stats['pending'],
        'rejected_count': stats['rejected'],
        'extract_form': extract_form,
        'ai_configured': is_ai_configured(),
        'can_manage_archive': user_can_manage_archive(request.user),
    })


@login_required
def textbook_extract(request, pk):
    if request.method != 'POST':
        return redirect('ai_engine:textbook_detail', pk=pk)

    textbook = _get_textbook_or_404(request, pk)

    if not textbook.can_extract:
        messages.warning(request, 'استخراج در حال انجام است — لطفاً صبر کنید.')
        return redirect('ai_engine:textbook_detail', pk=pk)

    if not is_ai_configured():
        messages.error(
            request,
            'AI_API_KEY در .env تنظیم نشده — استخراج بدون API ممکن نیست.',
        )
        return redirect('ai_engine:textbook_detail', pk=pk)

    extract_form = TextbookExtractForm(request.POST, textbook=textbook.content_source)
    if not extract_form.is_valid():
        messages.error(request, 'تعداد سوال یا سختی نامعتبر است.')
        return redirect('ai_engine:textbook_detail', pk=pk)

    source = textbook.content_source
    source.extract_max_questions = extract_form.cleaned_data['max_questions']
    source.extract_target_difficulty = extract_form.cleaned_data['target_difficulty']
    source.save(update_fields=[
        'extract_max_questions',
        'extract_target_difficulty',
        'updated_at',
    ])

    if is_puter_browser_mode():
        source.status = TextbookStatus.EXTRACTING
        source.error_message = ''
        source.save(update_fields=['status', 'error_message', 'updated_at'])
        return redirect('ai_engine:textbook_extract_puter', pk=textbook.pk)

    try:
        mode = start_textbook_extraction(textbook)
        if mode == 'sync':
            textbook.refresh_from_db()
            if textbook.status == TextbookStatus.PENDING_REVIEW:
                stats = textbook.question_stats()
                messages.success(
                    request,
                    f'استخراج تمام شد — {stats["total"]} سوال آماده بررسی است.',
                )
            elif textbook.status == TextbookStatus.FAILED:
                messages.error(request, textbook.error_message or 'استخراج ناموفق بود.')
        else:
            messages.info(
                request,
                'استخراج شروع شد — همین صفحه وضعیت را نشان می‌دهد (حدود ۴۵–۹۰ ثانیه).',
            )
    except Exception as exc:
        messages.error(request, str(exc))

    return redirect('ai_engine:textbook_detail', pk=pk)


@login_required
def textbook_extract_puter(request, pk):
    """استخراج AI با Puter.js در مرورگر — بدون API key سرور."""
    if not is_puter_browser_mode():
        return redirect('ai_engine:textbook_detail', pk=pk)

    textbook = _get_textbook_or_404(request, pk)
    source = textbook.content_source
    notify_user_id = textbook.teacher_id or source.teacher_id

    try:
        config, full_text = build_puter_extraction_config(source)
    except Exception as exc:
        fail_textbook_extraction(source, str(exc), notify_user_id=notify_user_id)
        messages.error(request, str(exc))
        return redirect('ai_engine:textbook_detail', pk=pk)

    request.session[f'puter_extract_text_{source.pk}'] = full_text[:100_000]

    return render(request, 'ai_engine/textbook_extract_puter.html', {
        'textbook': textbook,
        'source': source,
        'puter_config_json': json.dumps(config, ensure_ascii=False),
        'save_url': reverse('ai_engine:textbook_extract_puter_save', kwargs={'pk': textbook.pk}),
        'detail_url': reverse('ai_engine:textbook_detail', kwargs={'pk': textbook.pk}),
    })


@login_required
@require_POST
def textbook_extract_puter_save(request, pk):
    if not is_puter_browser_mode():
        return JsonResponse({'ok': False, 'error': 'حالت Puter فعال نیست.'}, status=400)

    textbook = _get_textbook_or_404(request, pk)
    source = textbook.content_source
    notify_user_id = textbook.teacher_id or source.teacher_id
    detail_url = reverse('ai_engine:textbook_detail', kwargs={'pk': textbook.pk})

    try:
        body = json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'ok': False, 'error': 'JSON نامعتبر'}, status=400)

    if body.get('error'):
        fail_textbook_extraction(source, str(body['error']), notify_user_id=notify_user_id)
        return JsonResponse({'ok': False, 'error': body['error'], 'redirect': detail_url})

    full_text = request.session.pop(f'puter_extract_text_{source.pk}', '')
    approved = body.get('approved') or []
    rejected = body.get('rejected') or []

    try:
        count = save_extraction_results(
            source,
            full_text=full_text,
            approved=approved,
            rejected=rejected,
            notify_user_id=notify_user_id,
        )
        return JsonResponse({'ok': True, 'count': count, 'redirect': detail_url})
    except Exception as exc:
        fail_textbook_extraction(source, str(exc), notify_user_id=notify_user_id)
        return JsonResponse({'ok': False, 'error': str(exc), 'redirect': detail_url})


@login_required
def question_bank_extract(request):
    if request.method != 'POST':
        return redirect('ai_engine:question_bank')

    if not user_can_manage_textbooks(request.user):
        return HttpResponseForbidden('دسترسی ندارید.')

    form = QuestionBankExtractForm(request.POST, user=request.user)
    if not form.is_valid():
        messages.error(request, 'کتاب، تعداد سوال یا سختی نامعتبر است.')
        return redirect('ai_engine:question_bank')

    textbook = form.cleaned_data['textbook']
    if not user_can_access_textbook(request.user, textbook):
        raise Http404

    if not is_ai_configured():
        messages.error(request, 'AI_API_KEY در .env تنظیم نشده است.')
        return redirect('ai_engine:question_bank')

    textbook.extract_max_questions = form.cleaned_data['max_questions']
    textbook.extract_target_difficulty = form.cleaned_data['target_difficulty']
    textbook.save(update_fields=[
        'extract_max_questions',
        'extract_target_difficulty',
        'updated_at',
    ])

    if not textbook.can_extract:
        messages.warning(request, 'استخراج در حال انجام است — لطفاً صبر کنید.')
        return redirect('ai_engine:textbook_detail', pk=textbook.pk)

    detail_pk = textbook.pk
    if is_puter_browser_mode():
        source = textbook.content_source
        source.status = TextbookStatus.EXTRACTING
        source.error_message = ''
        source.save(update_fields=['status', 'error_message', 'updated_at'])
        return redirect('ai_engine:textbook_extract_puter', pk=textbook.pk)

    try:
        mode = start_textbook_extraction(textbook)
        if mode == 'sync':
            textbook.refresh_from_db()
            if textbook.status == TextbookStatus.PENDING_REVIEW:
                stats = textbook.question_stats()
                messages.success(
                    request,
                    f'استخراج تمام شد — {stats["total"]} سوال ساخته شد.',
                )
            elif textbook.status == TextbookStatus.FAILED:
                messages.error(request, textbook.error_message or 'استخراج ناموفق بود.')
        else:
            messages.info(
                request,
                f'استخراج «{textbook.title}» شروع شد — در صفحه کتاب وضعیت را ببینید.',
            )
    except Exception as exc:
        messages.error(request, str(exc))

    return redirect('ai_engine:textbook_detail', pk=detail_pk)


@login_required
def textbook_finalize(request, pk):
    if request.method != 'POST':
        return redirect('ai_engine:textbook_detail', pk=pk)

    textbook = _get_textbook_or_404(request, pk)
    source = textbook.content_source
    if not source.can_finalize:
        messages.warning(request, 'حداقل یک سوال تأیید‌شده لازم است.')
        return redirect('ai_engine:textbook_detail', pk=pk)

    source.status = TextbookStatus.APPROVED
    source.save(update_fields=['status', 'updated_at'])
    Textbook.objects.filter(archive_source=source).update(status=TextbookStatus.APPROVED)
    stats = textbook.question_stats()
    messages.success(
        request,
        f'{stats["approved"]} سوال تأیید شد — از صفحه کتاب «ساخت بازی» را بزنید.',
    )
    return redirect('ai_engine:textbook_detail', pk=pk)


@login_required
def question_bank(request):
    if not user_can_manage_textbooks(request.user):
        return HttpResponseForbidden('دسترسی ندارید.')

    base_qs = get_question_queryset(request.user).order_by('-updated_at', '-id')
    filter_form = QuestionBankFilterForm(request.GET or None, user=request.user)
    filtered_qs = _apply_question_bank_filters(base_qs, filter_form)

    stats = _question_bank_stats(base_qs)
    filtered_stats = _question_bank_stats(filtered_qs)
    has_active_filter = bool(request.GET) and filtered_stats['total'] != stats['total']
    topics = (
        base_qs.exclude(topic='')
        .values_list('topic', flat=True)
        .distinct()
        .order_by('topic')[:20]
    )

    paginator = Paginator(filtered_qs, 25)
    page = paginator.get_page(request.GET.get('page'))

    bank_query = request.GET.urlencode()
    textbooks = get_textbook_queryset(request.user)
    extract_form = QuestionBankExtractForm(user=request.user)

    return render(request, 'ai_engine/question_bank.html', {
        'filter_form': filter_form,
        'extract_form': extract_form,
        'page_obj': page,
        'questions': page.object_list,
        'stats': stats,
        'filtered_stats': filtered_stats,
        'has_active_filter': has_active_filter,
        'topics': topics,
        'bank_query': bank_query,
        'textbooks': textbooks,
        'ai_configured': is_ai_configured(),
        **get_teacher_portal_context(request.user),
    })


@login_required
def question_bank_bulk(request):
    if request.method != 'POST':
        return redirect('ai_engine:question_bank')

    if not user_can_manage_textbooks(request.user):
        return HttpResponseForbidden('دسترسی ندارید.')

    action = request.POST.get('action', '')
    raw_ids = request.POST.getlist('question_ids')
    try:
        ids = [int(x) for x in raw_ids]
    except ValueError:
        messages.error(request, 'انتخاب نامعتبر است.')
        return redirect('ai_engine:question_bank')

    qs = get_question_queryset(request.user).filter(pk__in=ids)
    now = timezone.now()
    count = qs.count()

    if action == 'approve':
        qs.update(status=QuestionStatus.APPROVED, reviewed_at=now)
        messages.success(request, f'{count} سوال تأیید شد.')
    elif action == 'reject':
        qs.update(status=QuestionStatus.REJECTED, reviewed_at=now)
        messages.info(request, f'{count} سوال رد شد.')
    elif action == 'delete':
        deleted, _ = qs.delete()
        messages.warning(request, f'{deleted} سوال حذف شد.')
    elif action == 'approve_all_pending':
        updated = get_question_queryset(request.user).filter(
            status=QuestionStatus.PENDING,
        ).update(status=QuestionStatus.APPROVED, reviewed_at=now)
        messages.success(request, f'{updated} سوال در انتظار تأیید شد.')
    else:
        messages.error(request, 'عملیات نامعتبر.')

    query = request.POST.get('bank_query', '')
    url = reverse('ai_engine:question_bank')
    if query:
        return redirect(f'{url}?{query}')
    return redirect(url)


@login_required
def question_approve(request, pk, question_pk):
    if request.method != 'POST':
        return redirect('ai_engine:textbook_detail', pk=pk)

    textbook = _get_textbook_or_404(request, pk)
    question = _get_question_or_404(textbook, question_pk)
    question.status = QuestionStatus.APPROVED
    question.reviewed_at = timezone.now()
    question.save(update_fields=['status', 'reviewed_at', 'updated_at'])
    refresh_textbook_question_count(textbook.content_source)
    messages.success(request, 'سوال تأیید شد.')
    return _question_redirect(request, textbook)


@login_required
def question_reject(request, pk, question_pk):
    if request.method != 'POST':
        return redirect('ai_engine:textbook_detail', pk=pk)

    textbook = _get_textbook_or_404(request, pk)
    question = _get_question_or_404(textbook, question_pk)
    question.status = QuestionStatus.REJECTED
    question.reviewed_at = timezone.now()
    question.save(update_fields=['status', 'reviewed_at', 'updated_at'])
    refresh_textbook_question_count(textbook.content_source)
    messages.info(request, 'سوال رد شد.')
    return _question_redirect(request, textbook)


@login_required
def question_edit(request, pk, question_pk):
    textbook = _get_textbook_or_404(request, pk)
    question = _get_question_or_404(textbook, question_pk)

    if request.method == 'POST':
        form = ExtractedQuestionForm(request.POST, instance=question)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.status == QuestionStatus.REJECTED:
                updated.status = QuestionStatus.PENDING
            updated.reviewed_at = timezone.now()
            updated.save()
            messages.success(request, 'سوال ذخیره شد.')
            return _question_redirect(request, textbook)
    else:
        form = ExtractedQuestionForm(instance=question)

    return render(request, 'ai_engine/question_edit.html', {
        'textbook': textbook,
        'question': question,
        'form': form,
        'from_bank': request.GET.get('next') == 'bank',
        'bank_query': request.GET.get('bank_query', ''),
    })


@login_required
def question_bulk_approve(request, pk):
    if request.method != 'POST':
        return redirect('ai_engine:textbook_detail', pk=pk)

    textbook = _get_textbook_or_404(request, pk)
    source = textbook.content_source
    now = timezone.now()
    updated = source.questions.filter(status=QuestionStatus.PENDING).update(
        status=QuestionStatus.APPROVED,
        reviewed_at=now,
    )
    refresh_textbook_question_count(source)
    messages.success(request, f'{updated} سوال تأیید شد.')
    return redirect('ai_engine:textbook_detail', pk=pk)
