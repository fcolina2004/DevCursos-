import os
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from cursos.models import Profesor


class Command(BaseCommand):
    help = "Crea el superusuario desde variables de entorno si no existe"

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USER")
        email = os.environ.get("ADMIN_EMAIL", "admin@devcursos.com")
        password = os.environ.get("ADMIN_PASSWORD")

        if not username or not password:
            self.stdout.write("Variables ADMIN_USER o ADMIN_PASSWORD no configuradas.")
            return

        user, creado = User.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if creado:
            user.set_password(password)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Superusuario '{username}' creado."))
        else:
            self.stdout.write(f"El superusuario '{username}' ya existe.")

        # Opcional: vincula este usuario al profesor principal para poder entrar a /profesor/
        profesor = Profesor.objects.filter(email="profesor@devcursos.com").first()
        if profesor and profesor.user is None:
            profesor.user = user
            profesor.save(update_fields=["user"])
            self.stdout.write(self.style.SUCCESS("Usuario vinculado al panel de Profesor."))
