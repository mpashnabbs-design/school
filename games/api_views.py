from django.db.models import Avg, Count
from django.http import Http404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import UserRole
from games.models import GameAttempt, GameQuestion
from games.permissions import get_student_game_queryset
from games.serializers import AnswerSubmitSerializer, GamePlaySerializer, HintRequestSerializer
from games.services.hint import get_teacher_hint
from games.services.scoring import answers_match


class GamePlayAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        game = get_student_game_queryset(request.user).filter(pk=pk).first()
        if not game and request.user.role != UserRole.STUDENT:
            from games.permissions import get_teacher_game_queryset
            game = get_teacher_game_queryset(request.user).filter(pk=pk).first()
        if not game:
            raise Http404
        if request.user.role == UserRole.STUDENT and not game.is_published:
            raise Http404
        return Response(GamePlaySerializer(game, context={'request': request}).data)


class GameHintAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != UserRole.STUDENT:
            return Response({'detail': 'فقط دانش‌آموز'}, status=status.HTTP_403_FORBIDDEN)

        game = get_student_game_queryset(request.user).filter(pk=pk).first()
        if not game:
            raise Http404

        ser = HintRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        qid = ser.validated_data['question_id']
        question = game.game_questions.filter(pk=qid).first()
        if not question:
            return Response({'detail': 'سوال یافت نشد.'}, status=status.HTTP_404_NOT_FOUND)

        hint = get_teacher_hint(
            question_text=question.text,
            topic=question.topic,
            student_attempt=ser.validated_data.get('student_attempt', ''),
        )
        return Response({'hint': hint, 'question_id': qid})


class GameSubmitAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != UserRole.STUDENT:
            return Response({'detail': 'فقط دانش‌آموز'}, status=status.HTTP_403_FORBIDDEN)

        game = get_student_game_queryset(request.user).filter(pk=pk).first()
        if not game:
            raise Http404

        ser = AnswerSubmitSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        answers = ser.validated_data['answers']
        hints_used = ser.validated_data.get('hints_used') or {}

        questions = list(game.game_questions.all())
        results = []
        correct = 0
        total_hints = 0
        for q in questions:
            given = str(answers.get(str(q.id), answers.get(q.id, ''))).strip()
            q_hints = int(hints_used.get(str(q.id), hints_used.get(q.id, 0)) or 0)
            total_hints += q_hints
            ok = answers_match(given, q.answer) if given else False
            if ok:
                correct += 1
            results.append({
                'question_id': q.id,
                'question_text': q.text,
                'topic': q.topic,
                'given': given,
                'correct': ok,
                'expected': '' if ok else q.answer,
                'hints_used': q_hints,
            })

        total = len(questions)
        score = round(100 * correct / total) if total else 0
        attempt = GameAttempt.objects.create(
            game=game,
            student=request.user,
            score=score,
            total_questions=total,
            correct_count=correct,
            hints_total=total_hints,
            answers_json=results,
        )
        return Response({
            'score': score,
            'correct_count': correct,
            'total_questions': total,
            'hints_total': total_hints,
            'results': results,
            'attempt_id': attempt.id,
        })
