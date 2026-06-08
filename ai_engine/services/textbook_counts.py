from __future__ import annotations

from django.db.models import Count, IntegerField, OuterRef, Subquery

from ai_engine.models import ExtractedQuestion, QuestionStatus, Textbook


def refresh_textbook_question_count(textbook: Textbook) -> int:
    count = textbook.questions.count()
    if textbook.question_count != count:
        textbook.question_count = count
        textbook.save(update_fields=['question_count', 'updated_at'])
    return count


def refresh_textbook_question_counts(textbook_ids) -> None:
    if not textbook_ids:
        return
    for textbook in Textbook.objects.filter(pk__in=textbook_ids):
        refresh_textbook_question_count(textbook)


def annotate_textbook_counts(qs):
    """شمارش دقیق با Subquery — بدون تداخل select_related."""
    total_sq = (
        ExtractedQuestion.objects.filter(textbook_id=OuterRef('pk'))
        .values('textbook_id')
        .annotate(c=Count('id'))
        .values('c')
    )
    approved_sq = (
        ExtractedQuestion.objects.filter(
            textbook_id=OuterRef('pk'),
            status=QuestionStatus.APPROVED,
        )
        .values('textbook_id')
        .annotate(c=Count('id'))
        .values('c')
    )
    return qs.annotate(
        total_questions=Subquery(total_sq, output_field=IntegerField()),
        approved_questions=Subquery(approved_sq, output_field=IntegerField()),
    )
