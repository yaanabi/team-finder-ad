from django.urls import path

from projects import views

app_name = "projects"

urlpatterns = [
    path("list/", views.ProjectListView.as_view(), name="list"),
    path("create-project/", views.ProjectCreateView.as_view(), name="create"),
    path("<int:project_id>/", views.ProjectDetailView.as_view(), name="detail"),
    path("<int:project_id>/edit/", views.ProjectUpdateView.as_view(), name="edit"),
    path("<int:project_id>/complete/", views.ProjectCompleteView.as_view(), name="complete"),
    path(
        "<int:project_id>/toggle-participate/",
        views.ProjectParticipationView.as_view(),
        name="participate",
    ),
    path("skills/", views.SkillListView.as_view(), name="skills"),
    path("<int:project_id>/skills/add/", views.ProjectSkillAddView.as_view(), name="skill_add"),
    path(
        "<int:project_id>/skills/<int:skill_id>/remove/",
        views.ProjectSkillRemoveView.as_view(),
        name="skill_remove",
    ),

]
