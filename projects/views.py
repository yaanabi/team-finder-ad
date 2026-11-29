import json

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import ProjectForm, SkillAddForm
from .models import Project, Skill


class ProjectListView(ListView):
    """Просмотр списка проектов"""
    model = Project
    template_name = "projects/project_list.html"
    context_object_name = "projects"
    paginate_by = 12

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


# Иногда у меня падала ошибка с csrf токеном, т.к POST запросы в js отправляются и ожидают токен
# поэтому на всякий всегда буду отправлять csrf token
# через ensure_csrf_cookie в project-detail чтобы ошибки не было
@method_decorator(ensure_csrf_cookie, name="dispatch")
class ProjectDetailView(DetailView):
    """Просмотр карточки проекта"""

    model = Project
    template_name = "projects/project-details.html"
    context_object_name = "project"

    def get_queryset(self):
        # от n+1 в шаблонах
        return Project.objects.select_related(
            "owner"
        ).prefetch_related(
            "participants",
            "skills"
        )


class ProjectCreateView(LoginRequiredMixin, CreateView):
    """Создание проекта"""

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
        return reverse("projects:detail", kwargs={"pk": self.object.pk})


class ProjectUpdateView(LoginRequiredMixin, UpdateView):
    """Редактирование проекта"""

    form_class = ProjectForm
    template_name = "projects/create-project.html"
    extra_context = {"is_edit": True}

    def get_queryset(self):
        # Возвращаю только проекты владельцем которых является пользователь
        return Project.objects.filter(owner=self.request.user)

    def get_success_url(self):
        return reverse("projects:detail", kwargs={"pk": self.object.pk})


class JsonLoginRequiredMixin(LoginRequiredMixin):
    """
    переопределенный LoginRequiredMixin который возвращает ответ в json формате
    Нужен т.к дефолтный LoginRequiredMixin перенаправляет на страницу входа,
    а для запросов отправленных из js нужен ответ в формате json
    """
    def handle_no_permission(self):
        return JsonResponse(
            {"status": "error", "error": "Необходимо войти в аккаунт."}, status=403,
        )


class ProjectCompleteView(JsonLoginRequiredMixin, View):
    """View для закрытия проекта"""

    http_method_names = ["post"]

    @transaction.atomic
    def post(self, request, pk):
        # select for update чтобы не было гонки между двумя одновременными запросами
        project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
        if project.owner_id != request.user.pk:
            return JsonResponse(
                {"status": "error", "error": "Завершить проект может только автор."},
                status=403,
            )
        if project.status != Project.ProjectStatuses.OPEN:
            return JsonResponse(
                {"status": "error", "error": "Проект уже закрыт."}, status=400,
            )
        project.status = Project.ProjectStatuses.CLOSED
        project.save(update_fields=["status"])
        return JsonResponse({"status": "ok", "project_status": project.status})


class ProjectParticipationView(JsonLoginRequiredMixin, View):
    """View для добавления/удаления пользователя как участника проекта"""
    http_method_names = ["post"]

    @transaction.atomic
    def post(self, request, pk):
        # select for update чтобы не было гонки между двумя одновременными запросами
        project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
        if project.owner_id == request.user.pk:
            return JsonResponse(
                {"status": "error", "error": "Автор остаётся участником проекта."},
                status=403,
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
            ).values("id", "name")[:10]
        )
        return JsonResponse(list(skills), safe=False)


class ProjectSkillAddView(JsonLoginRequiredMixin, View):
    """Добавление навыка к проекту."""

    http_method_names = ["post"]

    @transaction.atomic
    def post(self, request, pk):
        # for update тут для избежания гонки при добавлении навыка
        # джанго в m2m не добавляет конечно связь если она уже есть, но мне надо возвращать
        # added в ответе, пришлось добавить блокировку
        project = get_object_or_404(
            Project.objects.select_for_update(),
            pk=pk,
        )

        if project.owner_id != request.user.pk:
            return JsonResponse(
                {
                    "status": "error",
                    "error": "Изменять навыки может только автор проекта.",
                },
                status=403,
            )

        try:
            data = json.loads(request.body)
        except ValueError:
            return JsonResponse(
                {"status": "error", "error": "Некорректный JSON."},
                status=400,
            )

        if not isinstance(data, dict):
            return JsonResponse(
                {"status": "error", "error": "Ожидается JSON-объект."},
                status=400,
            )

        form = SkillAddForm(data)
        if not form.is_valid():
            return JsonResponse(
                {"status": "error", "errors": form.errors},
                status=400,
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
    def post(self, request, pk, skill_id):
        project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
        if project.owner_id != request.user.pk:
            return JsonResponse(
                {"status": "error", "error": "Изменять навыки может только автор проекта."},
                status=403,
            )
        skill = get_object_or_404(project.skills, pk=skill_id)
        project.skills.remove(skill)
        return JsonResponse({"status": "ok"})
