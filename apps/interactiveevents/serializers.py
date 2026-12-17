from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from adhocracy4.categories.models import Category

from .models import Like
from .models import LiveQuestion


class LiveQuestionSerializer(serializers.ModelSerializer):
    MODERATION_FIELDS = (
        "is_answered",
        "is_hidden",
        "is_live",
        "is_on_shortlist",
    )
    category = serializers.StringRelatedField()
    likes = serializers.SerializerMethodField()

    class Meta:
        model = LiveQuestion
        exclude = ("module", "created", "modified")

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        view = self.context.get("view")
        can_moderate = bool(
            request
            and view
            and hasattr(view, "module")
            and request.user.has_perm(
                "a4_candy_interactive_events.moderate_livequestions",
                view.module,
            )
        )
        if not can_moderate:
            for field_name in self.MODERATION_FIELDS:
                field = fields.get(field_name)
                if field is not None:
                    field.read_only = True
        return fields

    def get_likes(self, livequestion):
        session = self.context["request"].session.session_key
        session_like = bool(
            livequestion.livequestion_likes.filter(session=session).first()
        )
        if hasattr(livequestion, "like_count"):
            like_count = livequestion.like_count
        else:
            like_count = 0
        result = {"count": like_count, "session_like": session_like}
        return result

    def create(self, validated_data):
        view = self.context["view"]
        module = view.module
        category_pk = view.kwargs.get("category")
        if category_pk:
            try:
                category_pk = int(category_pk)
            except (TypeError, ValueError):
                raise ValidationError(
                    {"category": ["Category does not belong to this module."]}
                )
            category = Category.objects.filter(pk=category_pk, module=module).first()
            if category is None:
                raise ValidationError(
                    {"category": ["Category does not belong to this module."]}
                )
            validated_data["category"] = category
        validated_data["module"] = module
        livequestion = super().create(validated_data)

        return livequestion


class LikeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Like
        fields = ("id",)

    def create(self, validated_data):
        return Like.objects.get_or_create(**validated_data)
