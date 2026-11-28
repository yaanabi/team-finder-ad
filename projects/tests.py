from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Project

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
            reverse("projects:detail", kwargs={"pk": project.pk}),
            fetch_redirect_response=False,
        )

    def test_create_project_requires_login(self):
        response = self.client.post(
            "/projects/create-project/",
            {"name": "asd"},
        )

        self.assertEqual(response.status_code, 302)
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
            reverse("projects:detail", kwargs={"pk": self.project.pk}),
            fetch_redirect_response=False,
        )

    def test_update_project_by_another_user(self):
        self.client.force_login(self.user)

        response = self.client.post(
            f"/projects/{self.project.pk}/edit/",
            {"name": "zxczxc"},
        )

        self.project.refresh_from_db()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.project.name, "Тестовый проект")

    def test_complete_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            f"/projects/{self.project.pk}/complete/",
        )

        self.project.refresh_from_db()

        self.assertEqual(response.status_code, 200)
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

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.project.status,
            Project.ProjectStatuses.OPEN,
        )


    def test_toggle_participation(self):
        self.client.force_login(self.user)

        url = f"/projects/{self.project.pk}/toggle-participate/"

        response = self.client.post(url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["participant"])
        self.assertEqual(response.json()["participants_count"], 2)
        self.assertTrue(
            self.project.participants.filter(pk=self.user.pk).exists()
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["participant"])
        self.assertEqual(response.json()["participants_count"], 1)
        self.assertFalse(
            self.project.participants.filter(pk=self.user.pk).exists()
        )
