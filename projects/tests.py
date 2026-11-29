from http import HTTPStatus

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from projects.models import Project, Skill
from team_finder.constants import SKILL_SUGGESTIONS_LIMIT

User = get_user_model()


class ProjectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            email="owner@example.com",
            password="testpassword",
            name="Иван",
            surname="Иванов",
            phone="+79991234567",
            avatar="avatars/test.png",
        )
        cls.user = User.objects.create_user(
            email="user@example.com",
            password="testpassword",
            name="Пётр",
            surname="Петров",
            phone="+79997654321",
            avatar="avatars/test.png",
        )
        cls.project = Project.objects.create(
            name="Тестовый проект",
            description="Описание проекта",
            owner=cls.owner,
        )
        cls.project.participants.add(cls.owner)

    def test_create_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            "/projects/create-project/",
            {
                "name": "qwe",
                "description": "asdasd",
                "github_url": "https://github.com/user/project",
                "status": Project.ProjectStatuses.OPEN,
            },
        )
        project = Project.objects.get(name="qwe")

        self.assertEqual(project.owner, self.owner)
        self.assertEqual(project.status, Project.ProjectStatuses.OPEN)
        # Владелец является участником
        self.assertTrue(
            project.participants.filter(pk=self.owner.pk).exists()
        )
        self.assertEqual(project.participants.count(), 1)
        # После создания должно редиректить в карточку проекта
        self.assertRedirects(
            response,
            reverse("projects:detail", kwargs={"project_id": project.pk}),
            fetch_redirect_response=False,
        )

    def test_create_project_requires_login(self):
        response = self.client.post(
            "/projects/create-project/",
            {"name": "asd"},
        )

        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertFalse(
            Project.objects.filter(name="asd").exists()
        )

    def test_update_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            f"/projects/{self.project.pk}/edit/",
            {
                "name": "zxc",
                "description": "asd",
                "github_url": "https://github.com/user/project",
                "status": Project.ProjectStatuses.OPEN,
            },
        )

        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "zxc")
        self.assertEqual(self.project.description, "asd")
        self.assertRedirects(
            response,
            reverse("projects:detail", kwargs={"project_id": self.project.pk}),
            fetch_redirect_response=False,
        )

    def test_update_project_by_another_user(self):
        self.client.force_login(self.user)

        response = self.client.post(
            f"/projects/{self.project.pk}/edit/",
            {"name": "zxczxc"},
        )

        self.project.refresh_from_db()

        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)
        self.assertEqual(self.project.name, "Тестовый проект")

    def test_complete_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            f"/projects/{self.project.pk}/complete/",
        )

        self.project.refresh_from_db()

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(
            self.project.status,
            Project.ProjectStatuses.CLOSED,
        )

    def test_complete_project_by_another_user(self):
        self.client.force_login(self.user)

        response = self.client.post(
            f"/projects/{self.project.pk}/complete/",
        )

        self.project.refresh_from_db()

        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        self.assertEqual(
            self.project.status,
            Project.ProjectStatuses.OPEN,
        )


    def test_toggle_participation(self):
        self.client.force_login(self.user)

        url = f"/projects/{self.project.pk}/toggle-participate/"

        response = self.client.post(url)

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.json()["participant"])
        self.assertEqual(response.json()["participants_count"], 2)
        self.assertTrue(
            self.project.participants.filter(pk=self.user.pk).exists()
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertFalse(response.json()["participant"])
        self.assertEqual(response.json()["participants_count"], 1)
        self.assertFalse(
            self.project.participants.filter(pk=self.user.pk).exists()
        )

    def test_skill_search(self):
        skills = []
        for number in range(SKILL_SUGGESTIONS_LIMIT, -1, -1):
            skill = Skill.objects.create(name=f"Python {number:02}")
            skills.append({"id": skill.pk, "name": skill.name})
        Skill.objects.create(name="Django")

        response = self.client.get(reverse("projects:skills"), {"q": "python"})

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.json(), list(reversed(skills))[:SKILL_SUGGESTIONS_LIMIT])

    def test_add_skill_to_project(self):
        self.client.force_login(self.owner)
        url = reverse("projects:skill_add", kwargs={"project_id": self.project.pk})

        response = self.client.post(
            url, {"name": "Python"}, content_type="application/json",
        )

        self.assertEqual(response.status_code, HTTPStatus.OK)
        skill = Skill.objects.get(name="Python")
        self.assertEqual(response.json()["skill_id"], skill.pk)
        self.assertTrue(response.json()["created"])
        self.assertTrue(response.json()["added"])
        self.assertTrue(self.project.skills.filter(pk=skill.pk).exists())

        response = self.client.post(
            url, {"skill_id": skill.pk}, content_type="application/json",
        )

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertFalse(response.json()["created"])
        self.assertFalse(response.json()["added"])
        self.assertEqual(Skill.objects.filter(name="Python").count(), 1)
        self.assertEqual(self.project.skills.count(), 1)

    def test_remove_skill_from_project(self):
        self.client.force_login(self.owner)
        skill = Skill.objects.create(name="Python")
        self.project.skills.add(skill)

        response = self.client.post(
            reverse(
                "projects:skill_remove",
                kwargs={"project_id": self.project.pk, "skill_id": skill.pk},
            ),
        )

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertFalse(self.project.skills.filter(pk=skill.pk).exists())
        self.assertTrue(Skill.objects.filter(pk=skill.pk).exists())

    def test_change_project_skills_by_another_user(self):
        self.client.force_login(self.user)
        skill = Skill.objects.create(name="Python")
        self.project.skills.add(skill)

        response = self.client.post(
            reverse("projects:skill_add", kwargs={"project_id": self.project.pk}),
            {"name": "Rust"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        self.assertFalse(Skill.objects.filter(name="Rust").exists())
        self.assertQuerySetEqual(self.project.skills.all(), [skill])

        response = self.client.post(
            reverse(
                "projects:skill_remove",
                kwargs={"project_id": self.project.pk, "skill_id": skill.pk},
            ),
        )

        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)
        self.assertQuerySetEqual(self.project.skills.all(), [skill])
        self.assertTrue(Skill.objects.filter(pk=skill.pk).exists())

    def test_filter_projects_by_skill(self):
        skill = Skill.objects.create(name="Python")
        self.project.skills.add(skill)
        other_project = Project.objects.create(name="Другой проект", owner=self.user)
        other_project.skills.add(Skill.objects.create(name="Python REST"))

        response = self.client.get(reverse("projects:list"), {"skill": "Python"})

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertQuerySetEqual(response.context["project_list"], [self.project])
        self.assertEqual(response.context["active_skill"], "Python")
