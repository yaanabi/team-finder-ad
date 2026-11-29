from django.urls import path

from . import views


app_name = "projects"

urlpatterns = [
    path("list/", views.ProjectListView.as_view(), name="list"),
    path("create-project/", views.ProjectCreateView.as_view(), name="create"),
    path("<int:pk>/", views.ProjectDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.ProjectUpdateView.as_view(), name="edit"),
    path("<int:pk>/complete/", views.ProjectCompleteView.as_view(), name="complete"),
    path(
        "<int:pk>/toggle-participate/",
        views.ProjectParticipationView.as_view(),
        name="participate",
    ),
    path("skills/", views.SkillListView.as_view(), name="skills"),
    path("<int:pk>/skills/add/", views.ProjectSkillAddView.as_view(), name="skill_add"),
    path(
        "<int:pk>/skills/<int:skill_id>/remove/",
        views.ProjectSkillRemoveView.as_view(),
        name="skill_remove",
    ),

]
