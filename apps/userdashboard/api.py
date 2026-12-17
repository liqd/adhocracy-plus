from django.db import transaction
from django.db.models import CharField
from django.db.models import Count
from django.db.models import ExpressionWrapper
from django.db.models import Q
from django.db.models import Value
from django.db.models.fields import BooleanField
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import BooleanFilter
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import mixins
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.fields import BooleanField as SerializerBooleanField
from rest_framework.fields import ChoiceField
from rest_framework.fields import empty
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from adhocracy4.api.permissions import ViewSetRulesPermission
from adhocracy4.comments.models import Comment
from adhocracy4.filters.rest_filters import DefaultsRestFilterSet
from adhocracy4.filters.rest_filters import DistinctOrderingFilter
from adhocracy4.projects.models import Project
from apps.ideas.models import Idea
from apps.mapideas.models import MapIdea
from apps.projects import helpers

from . import serializers


class ModerationCommentFilterSet(DefaultsRestFilterSet):
    is_reviewed = BooleanFilter()
    has_reports = BooleanFilter()

    defaults = {"is_reviewed": "false", "has_reports": "all"}


class ModerationCommentPagination(PageNumberPagination):
    page_size_query_param = "num_of_comments"
    max_page_size = 1000


class ModerationCommentViewSet(
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = serializers.ModerationCommentSerializer
    pagination_class = ModerationCommentPagination
    permission_classes = (ViewSetRulesPermission,)
    filter_backends = (DjangoFilterBackend, DistinctOrderingFilter)
    filterset_class = ModerationCommentFilterSet
    ordering_fields = ["created", "num_reports"]
    ordering = ["-num_reports"]
    # sets the attr for the distinct ordering in DistinctOrderingFilter
    distinct_ordering = "-created"
    lookup_field = "pk"

    def dispatch(self, request, *args, **kwargs):
        self.project_pk = kwargs.get("project_pk", "")
        return super().dispatch(request, *args, **kwargs)

    @property
    def project(self):
        return get_object_or_404(Project, pk=self.project_pk)

    def get_permission_object(self):
        return self.project

    def get_queryset(self):
        all_comments_project = helpers.get_all_comments_project(self.project)
        num_reports = Count("reports", distinct=True)
        return all_comments_project.annotate(num_reports=num_reports).annotate(
            has_reports=ExpressionWrapper(
                Q(num_reports__gt=0), output_field=BooleanField()
            )
        )

    def update(self, request, *args, **kwargs):
        # if "is_blocked" in self.request.data and request.data["is_blocked"]:
        # NotifyCreatorOnModeratorBlocked.send(self.get_object())
        return super().update(request, *args, **kwargs)

    @action(detail=True)
    def mark_read(self, request, **kwargs):
        comment = self.get_object()
        comment.is_reviewed = True
        comment.save(ignore_modified=True)
        serializer = self.get_serializer(comment)

        return Response(data=serializer.data, status=200)

    @action(detail=True)
    def mark_unread(self, request, **kwargs):
        comment = self.get_object()
        comment.is_reviewed = False
        comment.save(ignore_modified=True)
        serializer = self.get_serializer(comment)

        return Response(data=serializer.data, status=200)

    @property
    def rules_method_map(self):
        return ViewSetRulesPermission.default_rules_method_map._replace(
            GET="a4_candy_userdashboard.view_moderation_comment",
            PUT="a4_candy_userdashboard.change_moderation_comment",
            PATCH="a4_candy_userdashboard.change_moderation_comment",
            OPTIONS="a4_candy_userdashboard.view_moderation_comment",
        )


class ModerationItemPermission(ViewSetRulesPermission):
    def get_model_cls(self, request, view):
        return Comment

    def has_permission(self, request, view):
        if not view.detail:
            obj = view.get_permission_object()
            return self.has_object_permission(request, view, obj)
        return super().has_permission(request, view)


def _review_counts(*querysets):
    total = 0
    unread = 0
    for queryset in querysets:
        counts = queryset.aggregate(
            total=Count("pk", distinct=True),
            unread=Count("pk", distinct=True, filter=Q(is_reviewed=False)),
        )
        total += counts["total"]
        unread += counts["unread"]
    return {"unread": unread, "read": total - unread, "total": total}


class ModerationItemViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Combined list of comments and ideas for a project's moderation dashboard."""

    serializer_class = serializers.ModerationItemSerializer
    pagination_class = ModerationCommentPagination
    permission_classes = (ModerationItemPermission,)

    def dispatch(self, request, *args, **kwargs):
        self.project_pk = kwargs.get("project_pk", "")
        return super().dispatch(request, *args, **kwargs)

    @property
    def project(self):
        return get_object_or_404(Project, pk=self.project_pk)

    def get_permission_object(self):
        return self.project

    def get_queryset(self):
        params = self.request.query_params
        content_type = params.get("content_type", "all")
        is_reviewed = params.get("is_reviewed", "false")
        ordering = params.get("ordering", "-created")

        row_sets = []
        if content_type in ("all", "comments", "reported"):
            comments = self._comments_queryset(is_reviewed)
            if content_type == "reported":
                comments = comments.filter(num_reports__gt=0)
            row_sets.append(self._comment_rows(comments))
        if content_type in ("all", "ideas"):
            ideas = Idea.objects.filter(module__project=self.project)
            map_ideas = MapIdea.objects.filter(module__project=self.project)
            if is_reviewed.lower() != "all":
                reviewed = is_reviewed.lower() == "true"
                ideas = ideas.filter(is_reviewed=reviewed)
                map_ideas = map_ideas.filter(is_reviewed=reviewed)
            row_sets.append(self._idea_rows(ideas, "idea"))
            row_sets.append(self._idea_rows(map_ideas, "mapidea"))
        if not row_sets:
            return Comment.objects.none()
        return self._order_rows(row_sets[0].union(*row_sets[1:], all=True), ordering)

    def _comments_queryset(self, is_reviewed):
        comments = helpers.get_all_comments_project(self.project).annotate(
            num_reports=Count("reports", distinct=True)
        )
        if is_reviewed.lower() != "all":
            comments = comments.filter(is_reviewed=is_reviewed.lower() == "true")
        return comments

    @staticmethod
    def _comment_rows(comments):
        return (
            comments.annotate(item_type=Value("comment", output_field=CharField()))
            .values("pk", "created", "num_reports", "item_type")
            .order_by()
        )

    @staticmethod
    def _idea_rows(ideas, item_type):
        return (
            ideas.annotate(
                item_type=Value(item_type, output_field=CharField()),
                num_reports=Count("reports", distinct=True),
            )
            .values("pk", "created", "num_reports", "item_type")
            .order_by()
        )

    @staticmethod
    def _order_rows(rows, ordering):
        field = ordering.lstrip("-")
        if field not in ("num_reports", "created"):
            field = "created"
        prefix = "-" if ordering.startswith("-") else ""
        return rows.order_by(prefix + field, "-created")

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(self._resolve_items(page), many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(self._resolve_items(queryset), many=True)
        return Response(serializer.data)

    def _resolve_items(self, rows):
        rows = list(rows)
        item_types = ("comment", "idea", "mapidea")
        pks_by_type = {
            item_type: [row["pk"] for row in rows if row["item_type"] == item_type]
            for item_type in item_types
        }
        related = (
            "creator",
            "module__project__organisation",
            "moderator_feedback_text",
        )

        def by_pk(model, item_type, related_fields):
            return {
                obj.pk: obj
                for obj in model.objects.filter(pk__in=pks_by_type[item_type])
                .annotate(num_reports=Count("reports", distinct=True))
                .select_related(*related_fields)
            }

        items = {
            "comment": by_pk(Comment, "comment", ("creator",)),
            "idea": by_pk(Idea, "idea", related),
            "mapidea": by_pk(MapIdea, "mapidea", related),
        }
        return [
            items[row["item_type"]][row["pk"]]
            for row in rows
            if row["pk"] in items[row["item_type"]]
        ]

    @action(detail=False, methods=["get"], url_path="counts")
    def counts(self, request, **kwargs):
        comments = helpers.get_all_comments_project(self.project)
        reported_comments = comments.annotate(
            num_reports=Count("reports", distinct=True)
        ).filter(num_reports__gt=0)
        ideas = Idea.objects.filter(module__project=self.project)
        map_ideas = MapIdea.objects.filter(module__project=self.project)

        return Response(
            {
                "comments": _review_counts(comments),
                "reported": _review_counts(reported_comments),
                "ideas": _review_counts(ideas, map_ideas),
                "all": _review_counts(comments, ideas, map_ideas),
            }
        )

    @action(detail=False, methods=["post"], url_path="mark_all_read")
    def mark_all_read(self, request, **kwargs):
        updated = (
            helpers.get_all_comments_project(self.project)
            .filter(is_reviewed=False)
            .update(is_reviewed=True)
        )
        for model in (Idea, MapIdea):
            updated += model.objects.filter(
                module__project=self.project, is_reviewed=False
            ).update(is_reviewed=True)
        return Response({"updated": updated})

    @property
    def rules_method_map(self):
        return ViewSetRulesPermission.default_rules_method_map._replace(
            GET="a4_candy_userdashboard.view_moderation_comment",
            OPTIONS="a4_candy_userdashboard.view_moderation_comment",
            POST="a4_candy_userdashboard.change_moderation_comment",
        )


class ModerationIdeaViewSet(
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Handles the read state and feedback of ideas in the moderation dashboard."""

    model = Idea
    serializer_class = serializers.ModerationIdeaSerializer
    pagination_class = None
    permission_classes = (ModerationItemPermission,)
    lookup_field = "pk"

    def dispatch(self, request, *args, **kwargs):
        self.project_pk = kwargs.get("project_pk", "")
        return super().dispatch(request, *args, **kwargs)

    @property
    def project(self):
        return get_object_or_404(Project, pk=self.project_pk)

    def get_permission_object(self):
        return self.project

    def get_queryset(self):
        return self.model.objects.filter(module__project=self.project)

    @action(detail=True)
    def mark_read(self, request, **kwargs):
        idea = self.get_object()
        idea.is_reviewed = True
        idea.save(ignore_modified=True)
        return Response(data={"is_unread": False}, status=200)

    @action(detail=True)
    def mark_unread(self, request, **kwargs):
        idea = self.get_object()
        idea.is_reviewed = False
        idea.save(ignore_modified=True)
        return Response(data={"is_unread": True}, status=200)

    @action(
        detail=True,
        methods=["get", "post", "put", "patch", "delete"],
        url_path="feedback",
    )
    def feedback(self, request, **kwargs):
        idea = self.get_object()

        if request.method == "GET":
            feedback = idea.moderator_feedback_text
            if feedback is None:
                return Response(None)
            return Response(serializers.ModeratorFeedbackSerializer(feedback).data)

        mark_resolved = self._get_mark_resolved(request)
        with transaction.atomic():
            idea = self.get_queryset().select_for_update().get(pk=idea.pk)
            feedback = idea.moderator_feedback_text
            moderator_status = self._get_moderator_status(request, idea)

            if request.method == "POST":
                return self._save_feedback(
                    request, idea, feedback, moderator_status, mark_resolved
                )

            if feedback is None:
                return Response(status=404)

            if request.method in ("PUT", "PATCH"):
                return self._update_feedback(
                    request, idea, feedback, moderator_status, mark_resolved
                )

            return self._delete_feedback(
                idea, feedback, moderator_status, mark_resolved
            )

    @staticmethod
    def _get_mark_resolved(request):
        return SerializerBooleanField(required=False, default=True).run_validation(
            request.data.get("mark_resolved", empty)
        )

    @staticmethod
    def _get_moderator_status(request, idea):
        if "moderator_status" not in request.data:
            return empty
        return ChoiceField(
            choices=idea.moderator_status_choices, allow_null=True
        ).run_validation(request.data["moderator_status"])

    @staticmethod
    def _save_feedback(request, idea, feedback, moderator_status, mark_resolved):
        with transaction.atomic():
            if feedback is None:
                serializer = serializers.ModeratorFeedbackSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                feedback = serializer.save(creator=request.user)
                idea.moderator_feedback_text = feedback
                status_code = 201
            else:
                serializer = serializers.ModeratorFeedbackSerializer(
                    feedback, data=request.data, partial=True
                )
                serializer.is_valid(raise_exception=True)
                serializer.save()
                status_code = 200

            if moderator_status is not empty:
                idea.moderator_status = moderator_status
            if mark_resolved:
                idea.is_reviewed = True
            idea.save(ignore_modified=True)
        return Response(serializer.data, status=status_code)

    @staticmethod
    def _update_feedback(request, idea, feedback, moderator_status, mark_resolved):
        with transaction.atomic():
            serializer = serializers.ModeratorFeedbackSerializer(
                feedback,
                data=request.data,
                partial=request.method == "PATCH",
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            if moderator_status is not empty:
                idea.moderator_status = moderator_status
            if mark_resolved:
                idea.is_reviewed = True
            idea.save(ignore_modified=True)
        return Response(serializer.data)

    @staticmethod
    def _delete_feedback(idea, feedback, moderator_status, mark_resolved):
        idea.moderator_feedback_text = None
        if moderator_status is not empty:
            idea.moderator_status = moderator_status
        if mark_resolved:
            idea.is_reviewed = True
        idea.save(ignore_modified=True)
        feedback.delete()
        return Response(status=204)

    @property
    def rules_method_map(self):
        return ViewSetRulesPermission.default_rules_method_map._replace(
            GET="a4_candy_userdashboard.view_moderation_comment",
            OPTIONS="a4_candy_userdashboard.view_moderation_comment",
            POST="a4_candy_userdashboard.change_moderation_comment",
            PUT="a4_candy_userdashboard.change_moderation_comment",
            PATCH="a4_candy_userdashboard.change_moderation_comment",
            DELETE="a4_candy_userdashboard.change_moderation_comment",
        )


class ModerationMapIdeaViewSet(ModerationIdeaViewSet):
    model = MapIdea
