from functools import wraps
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from .models import Profesor


def obtener_profesor_activo(user):
    if not user or not user.is_authenticated:
        return None
    try:
        profesor = user.perfil_profesor
    except Profesor.DoesNotExist:
        return None
    return profesor if profesor.activo else None


def profesor_requerido(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        profesor = obtener_profesor_activo(request.user)
        if not profesor:
            raise PermissionDenied("Se requiere un perfil de profesor activo para acceder a esta sección.")
        request.profesor_actual = profesor
        return view_func(request, *args, **kwargs)

    return _wrapped_view


class ProfesorRequeridoMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        profesor = obtener_profesor_activo(request.user)
        if not profesor:
            raise PermissionDenied("Se requiere un perfil de profesor activo para acceder a esta sección.")
        request.profesor_actual = profesor
        return super().dispatch(request, *args, **kwargs)
