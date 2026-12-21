from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Público y estudiantes
    path("", views.inicio, name="inicio"),
    path("registro/", views.registro, name="registro"),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="cursos/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(next_page="inicio"), name="logout"),
    path("perfil/", views.perfil, name="perfil"),
    path("aula/<int:curso_id>/latido/", views.aula_latido, name="aula_latido"),

    # Apartado de profesores (aislado de /admin/)
    path("profesor/", views.profesor_panel, name="profesor_panel"),
    path("profesor/cursos/nuevo/", views.profesor_curso_crear, name="profesor_curso_crear"),
    path("profesor/cursos/<int:curso_id>/editar/", views.profesor_curso_editar, name="profesor_curso_editar"),
    path("profesor/cursos/<int:curso_id>/horarios/", views.profesor_horarios, name="profesor_horarios"),
    path("profesor/cursos/<int:curso_id>/inscritos/", views.profesor_inscritos, name="profesor_inscritos"),
]
