from celery import shared_task

from ai_engine.services.textbook_pipeline import process_textbook
from ai_engine.services.questions import extract_questions_from_text


@shared_task(bind=True, name='ai.process_textbook')
def task_process_textbook(self, textbook_id: int):
    try:
        self.update_state(state='PROGRESS', meta={'step': 'pdf_text'})
    except Exception:
        pass
    try:
        self.update_state(state='PROGRESS', meta={'step': 'ai_extract'})
    except Exception:
        pass
    return process_textbook(textbook_id)


@shared_task(bind=True, name='ai.extract_questions_from_pdf_text')
def task_extract_questions(self, text: str, grade: int = 6, max_questions: int = 15):
    try:
        self.update_state(state='PROGRESS', meta={'step': 'ai_extract'})
    except Exception:
        pass
    return extract_questions_from_text(text, grade=grade, max_questions=max_questions)


@shared_task(bind=True, name='ai.generate_game_questions')
def task_generate_game_questions(self, grade: int, count: int = 10, topic: str = 'جمع'):
    """غیرفعال — قانون ۳: سوالات فقط از PDF کتاب."""
    from ai_engine.services.questions import generate_game_questions
    try:
        self.update_state(state='PROGRESS', meta={'step': 'ai_generate'})
    except Exception:
        pass
    return generate_game_questions(grade=grade, count=count, topic=topic)
