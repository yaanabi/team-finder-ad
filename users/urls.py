from django.urls import path

from users import views

app_name = "users"

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.UserLoginView.as_view(), name="login"),
    path("logout/", views.UserLogoutView.as_view(), name="logout"),
    path("list/", views.UserListView.as_view(), name="list"),
    path("edit-profile/", views.ProfileUpdateView.as_view(), name="edit_profile"),
    path("change-password/", views.UserPasswordChangeView.as_view(), name="change_password"),
    path("<int:user_id>/", views.UserDetailView.as_view(), name="detail"),
]
