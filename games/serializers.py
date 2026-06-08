from rest_framework import serializers

from games.models import Game, GameQuestion


class HintRequestSerializer(serializers.Serializer):
    question_id = serializers.IntegerField()
    student_attempt = serializers.CharField(required=False, allow_blank=True, max_length=500)


class PlayQuestionSerializer(serializers.ModelSerializer):
    figure_url = serializers.SerializerMethodField()

    class Meta:
        model = GameQuestion
        fields = ['id', 'text', 'topic', 'difficulty', 'order', 'figure_url']

    def get_figure_url(self, obj):
        if not obj.figure_image:
            return None
        request = self.context.get('request')
        url = obj.figure_image.url
        if request:
            return request.build_absolute_uri(url)
        return url


class GamePlaySerializer(serializers.ModelSerializer):
    questions = PlayQuestionSerializer(source='game_questions', many=True, read_only=True)

    class Meta:
        model = Game
        fields = ['id', 'title', 'theme', 'question_count', 'questions']


class AnswerSubmitSerializer(serializers.Serializer):
    answers = serializers.DictField(
        child=serializers.CharField(allow_blank=True, max_length=500),
    )
    hints_used = serializers.DictField(
        child=serializers.IntegerField(min_value=0),
        required=False,
        default=dict,
    )
