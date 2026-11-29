import json
from http import HTTPStatus

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from projects.forms import ProjectForm, SkillAddForm
from projects.models import Project, Skill
from team_finder.constants import PAGE_SIZE, SKILL_SUGGESTIONS_LIMIT


class ProjectListView(ListView):
    """Просмотр списка проектов."""

    model = Project
    template_name = "projects/project_list.html"
    paginate_by = PAGE_SIZE

    def get_queryset(self):
        # от n+1 в шаблонах
        queryset =  (
            Project.objects.select_related("owner")
            .prefetch_related("participants")
        )
        skill = self.request.GET.get("skill", "")
        if skill:
            queryset = queryset.filter(skills__name=skill)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["all_skills"] = Skill.objects.values_list("name", flat=True)
        context["active_skill"] = self.request.GET.get("skill", "")
        return context


@method_decorator(ensure_csrf_cookie, name="dispatch")
class ProjectDetailView(DetailView):
    """Просмотр карточки проекта."""

    model = Project
    template_name = "projects/project-details.html"
    pk_url_kwarg = "project_id"

    def get_queryset(self):
        # от n+1 в шаблонах
        return Project.objects.select_related(
            "owner"
        ).prefetch_related(
            "participants",
            "skills"
        )


class ProjectCreateView(LoginRequiredMixin, CreateView):
    """Создание проекта."""

    form_class = ProjectForm
    template_name = "projects/create-project.html"
    extra_context = {"is_edit": False}

    @transaction.atomic
    def form_valid(self, form):
        # Добавляю владельца проекта в участники
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        self.object.participants.add(self.request.user)
        return response

    def get_success_url(self):
        return reverse("projects:detail", kwargs={"project_id": self.object.pk})


class ProjectUpdateView(LoginRequiredMixin, UpdateView):
    """Редактирование проекта."""

    form_class = ProjectForm
    template_name = "projects/create-project.html"
    extra_context = {"is_edit": True}
    pk_url_kwarg = "project_id"

    def get_queryset(self):
        # Возвращаю только проекты владельцем которых является пользователь
        return Project.objects.filter(owner=self.request.user)

    def get_success_url(self):
        return reverse("projects:detail", kwargs={"project_id": self.object.pk})


class JsonLoginRequiredMixin(LoginRequiredMixin):
    """Проверка авторизации для запросов, ожидающих JSON.

    Возвращает ошибку в формате JSON вместо перенаправления на страницу входа.
    """

    def handle_no_permission(self):
        return JsonResponse(
            {"status": "error", "error": "Необходимо войти в аккаунт."},
            status=HTTPStatus.FORBIDDEN,
        )


class ProjectCompleteView(JsonLoginRequiredMixin, View):
    """Завершение проекта."""

    http_method_names = ["post"]

    @transaction.atomic
    def post(self, request, project_id):
        # select for update чтобы не было гонки между двумя одновременными запросами
        project = get_object_or_404(Project.objects.select_for_update(), pk=project_id)
        if project.owner_id != request.user.pk:
            return JsonResponse(
                {"status": "error", "error": "Завершить проект может только автор."},
                status=HTTPStatus.FORBIDDEN,
            )
        if project.status != Project.ProjectStatuses.OPEN:
            return JsonResponse(
                {"status": "error", "error": "Проект уже закрыт."}, status=HTTPStatus.BAD_REQUEST,
            )
        project.status = Project.ProjectStatuses.CLOSED
        project.save(update_fields=["status"])
        return JsonResponse({"status": "ok", "project_status": project.status})


class ProjectParticipationView(JsonLoginRequiredMixin, View):
    """Управление участием пользователя в проекте."""

    http_method_names = ["post"]

    @transaction.atomic
    def post(self, request, project_id):
        # select for update чтобы не было гонки между двумя одновременными запросами
        project = get_object_or_404(Project.objects.select_for_update(), pk=project_id)
        if project.owner_id == request.user.pk:
            return JsonResponse(
                {"status": "error", "error": "Автор остаётся участником проекта."},
                status=HTTPStatus.FORBIDDEN,
            )
        is_participant = project.participants.filter(pk=request.user.pk).exists()
        if is_participant:
            project.participants.remove(request.user)
        else:
            project.participants.add(request.user)
        return JsonResponse({
            "status": "ok",
            "participant": not is_participant,
            "participants_count": project.participants.count(),
        })


class SkillListView(View):
    http_method_names = ["get"]

    def get(self, request):
        skill_name = request.GET.get("q", "")
        skills = (
            Skill.objects.filter(
                name__istartswith=skill_name
            ).values("id", "name")[:SKILL_SUGGESTIONS_LIMIT]
        )
        return JsonResponse(list(skills), safe=False)


class ProjectSkillAddView(JsonLoginRequiredMixin, View):
    """Добавление навыка к проекту."""

    http_method_names = ["post"]

    @transaction.atomic
    def post(self, request, project_id):
        # for update тут для избежания гонки при добавлении навыка
        # джанго в m2m не добавляет конечно связь если она уже есть, но мне надо возвращать
        # added в ответе, пришлось добавить блокировку
        project = get_object_or_404(
            Project.objects.select_for_update(),
            pk=project_id,
        )

        if project.owner_id != request.user.pk:
            return JsonResponse(
                {
                    "status": "error",
                    "error": "Изменять навыки может только автор проекта.",
                },
                status=HTTPStatus.FORBIDDEN,
            )

        try:
            data = json.loads(request.body)
        except ValueError:
            return JsonResponse(
                {"status": "error", "error": "Некорректный JSON."},
                status=HTTPStatus.BAD_REQUEST,
            )

        if not isinstance(data, dict):
            return JsonResponse(
                {"status": "error", "error": "Ожидается JSON-объект."},
                status=HTTPStatus.BAD_REQUEST,
            )

        form = SkillAddForm(data)
        if not form.is_valid():
            return JsonResponse(
                {"status": "error", "errors": form.errors},
                status=HTTPStatus.BAD_REQUEST,
            )

        skill_id = form.cleaned_data["skill_id"]

        if skill_id:
            skill = get_object_or_404(Skill, pk=skill_id)
            created = False
        else:
            skill, created = Skill.objects.get_or_create(
                name=form.cleaned_data["name"],
            )

        added = not project.skills.filter(pk=skill.pk).exists()
        if added:
            project.skills.add(skill)

        return JsonResponse({
            "skill_id": skill.pk,
            "created": created,
            "added": added,
            "id": skill.pk,
            "name": skill.name,
        })


class ProjectSkillRemoveView(JsonLoginRequiredMixin, View):
    http_method_names = ["post"]

    @transaction.atomic
    def post(self, request, project_id, skill_id):
        project = get_object_or_404(Project.objects.select_for_update(), pk=project_id)
        if project.owner_id != request.user.pk:
            return JsonResponse(
                {"status": "error", "error": "Изменять навыки может только автор проекта."},
                status=HTTPStatus.FORBIDDEN,
            )
        skill = get_object_or_404(project.skills, pk=skill_id)
        project.skills.remove(skill)
        return JsonResponse({"status": "ok"})
