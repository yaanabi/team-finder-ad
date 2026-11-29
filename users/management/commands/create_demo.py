from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from projects.models import Project


DEMO_USERS = [
    ("Анна", "Иванова", "Планировщик задач"),
    ("Иван", "Петров", "Каталог настольных игр"),
    ("Мария", "Смирнова", "Дневник путешествий"),
    ("Алексей", "Кузнецов", "Учёт личных расходов"),
    ("Елена", "Попова", "Поиск спортивной команды"),
    ("Дмитрий", "Соколов", "Сервис обмена книгами"),
    ("Ольга", "Лебедева", "Кулинарная книга"),
    ("Сергей", "Козлов", "Трекер привычек"),
    ("Наталья", "Новикова", "Календарь мероприятий"),
    ("Андрей", "Морозов", "Бот для изучения английского"),
    ("Татьяна", "Волкова", "Список фильмов к просмотру"),
    ("Михаил", "Соловьёв", "Онлайн-доска для заметок"),
    ("Екатерина", "Васильева", "Подбор маршрутов для прогулок"),
    ("Никита", "Зайцев", "Платформа для викторин"),
    ("Юлия", "Павлова", "Дневник тренировок"),
    ("Павел", "Семёнов", "Сайт волонтёрских проектов"),
    ("Дарья", "Голубева", "Сервис поиска репетиторов"),
    ("Артём", "Виноградов", "Органайзер учебных материалов"),
    ("Полина", "Богданова", "Поиск попутчиков"),
    ("Максим", "Фёдоров", "Каталог местных мастерских"),
]


class Command(BaseCommand):
    help = "Создать 20 демо пользаков с проектами, поворный запуск не создаст дубликатов"

    def handle(self, *args, **options):
        User = get_user_model()
        users_created = 0
        projects_created = 0
        try:
            for number, (name, surname, project_name) in enumerate(DEMO_USERS, start=1):
                email = f"demo{number}@example.com"
                user = User.objects.filter(email=email).first()
                if user is None:
                    try:
                        user = User.objects.create_user(
                            email=email,
                            password="demo-password-123",
                            name=name,
                            surname=surname,
                            phone=f"+7900100{number:04}",
                            about="Ищу команду для совместной работы над pet-проектами.",
                        )
                    except Exception as e:
                        raise CommandError(f"Не удалось создать {email}: {e}") from e

                    users_created += 1

                project, created = Project.objects.get_or_create(
                    owner=user,
                    name=project_name,
                    defaults={
                        "description": f"для разработки проекта {project_name}.",
                    },
                )
                project.participants.add(user)
                projects_created += int(created)

        finally:
            self.stdout.write(
                f"Создано пользователей: {users_created}\n"
                f"Создано проектов: {projects_created}"
            )
            self.stdout.write("Пароль новых демо пользователей: demo-password-123")
