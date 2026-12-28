from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profesor(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="perfil_profesor",
    )
    nombre = models.CharField(max_length=100)
    especialidad = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Profesor"
        verbose_name_plural = "Profesores"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Curso(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField()
    proposito = models.TextField(blank=True, null=True)
    profesor = models.ForeignKey(
        Profesor,
        on_delete=models.CASCADE,
        related_name="cursos",
    )
    cupos_disponibles = models.PositiveIntegerField(default=20)
    imagen = models.URLField(
        blank=True,
        null=True,
        help_text="Pega aquí el enlace externo de la imagen (recomendado para Render).",
    )

    # Campos para el aula virtual
    aula_visible = models.BooleanField(
        default=True,
        verbose_name="Aula virtual visible",
        help_text="Si está desactivado, los estudiantes verán 'Contenido disponible próximamente'.",
    )
    link_meet = models.URLField(
        blank=True,
        null=True,
        help_text="Enlace de la sala de Google Meet",
    )
    contenido_bibliografico = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        verbose_name="Contenido Bibliográfico (Enlace directo)",
        help_text="Pega el enlace directo a la investigación, glosario o PDF en español",
    )
    video_youtube = models.TextField(
        blank=True,
        null=True,
        verbose_name="Código HTML de inserción de YouTube",
        help_text="Pega aquí todo el código iframe proporcionado por YouTube",
    )

    class Meta:
        verbose_name = "Curso"
        verbose_name_plural = "Cursos"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Horario(models.Model):
    DIAS_SEMANA = [
        ("LUN", "Lunes"),
        ("MAR", "Martes"),
        ("MIE", "Miércoles"),
        ("JUE", "Jueves"),
        ("VIE", "Viernes"),
        ("SAB", "Sábado"),
    ]

    curso = models.ForeignKey(
        Curso,
        on_delete=models.CASCADE,
        related_name="horarios",
    )
    dia = models.CharField(max_length=3, choices=DIAS_SEMANA)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    class Meta:
        verbose_name = "Horario"
        verbose_name_plural = "Horarios"
        ordering = ["dia", "hora_inicio"]

    def clean(self):
        super().clean()
        if self.hora_inicio and self.hora_fin and self.hora_fin <= self.hora_inicio:
            raise ValidationError("La hora de fin debe ser posterior a la hora de inicio.")

    def __str__(self):
        return f"{self.curso.nombre} - {self.get_dia_display()} ({self.hora_inicio:%H:%M} a {self.hora_fin:%H:%M})"


class Estudiante(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="estudiante",
    )
    carnet = models.CharField(max_length=20, unique=True, blank=True, null=True)
    carrera = models.CharField(max_length=100, default="Informática")
    foto_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        verbose_name="URL de foto de perfil",
        help_text="Enlace directo a una imagen pública (en Render el almacenamiento local es efímero).",
    )

    class Meta:
        verbose_name = "Estudiante"
        verbose_name_plural = "Estudiantes"

    @property
    def iniciales(self):
        nombre = (self.user.first_name or "").strip()
        apellido = (self.user.last_name or "").strip()
        if nombre and apellido:
            return f"{nombre[0]}{apellido[0]}".upper()
        if nombre:
            return nombre[:2].upper()
        return (self.user.username[:2] or "DC").upper()

    def __str__(self):
        return f"{self.user.username} ({self.carnet or 'Sin carnet'})"


class Inscripcion(models.Model):
    class Meta:
        verbose_name = "Inscripción"
        verbose_name_plural = "Inscripciones"
        constraints = [
            models.UniqueConstraint(
                fields=["estudiante", "horario_elegido"],
                condition=models.Q(horario_elegido__isnull=False),
                name="unique_estudiante_horario",
            )
        ]

    estudiante = models.ForeignKey(
        Estudiante,
        on_delete=models.CASCADE,
        related_name="inscripciones",
    )
    curso = models.ForeignKey(
        Curso,
        on_delete=models.CASCADE,
        related_name="inscripciones",
    )
    horario_elegido = models.ForeignKey(
        Horario,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="inscripciones",
    )
    fecha_inscripcion = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        if not self.horario_elegido or not self.estudiante_id:
            return

        h_nuevo = self.horario_elegido
        previas = (
            Inscripcion.objects.filter(estudiante_id=self.estudiante_id)
            .exclude(pk=self.pk)
            .select_related("curso", "horario_elegido")
            .prefetch_related("curso__horarios")
        )

        for inscripcion in previas:
            horarios_existentes = (
                [inscripcion.horario_elegido]
                if inscripcion.horario_elegido
                else list(inscripcion.curso.horarios.all())
            )
            for h_existente in horarios_existentes:
                if (
                    h_existente
                    and h_nuevo.dia == h_existente.dia
                    and (h_nuevo.hora_inicio < h_existente.hora_fin)
                    and (h_nuevo.hora_fin > h_existente.hora_inicio)
                ):
                    raise ValidationError(
                        f"No es posible la inscripción. El horario seleccionado "
                        f"({h_nuevo.get_dia_display()} {h_nuevo.hora_inicio:%H:%M}-{h_nuevo.hora_fin:%H:%M}) "
                        f"se cruza con tu curso ya inscrito '{inscripcion.curso.nombre}' "
                        f"({h_existente.get_dia_display()} {h_existente.hora_inicio:%H:%M}-{h_existente.hora_fin:%H:%M})."
                    )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.estudiante} -> {self.curso.nombre} ({self.horario_elegido or 'General'})"


class AvisoCurso(models.Model):
    curso = models.ForeignKey(
        Curso,
        on_delete=models.CASCADE,
        related_name="avisos",
    )
    profesor = models.ForeignKey(
        Profesor,
        on_delete=models.CASCADE,
        related_name="avisos_publicados",
    )
    mensaje = models.TextField(max_length=600)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Aviso de curso"
        verbose_name_plural = "Avisos de cursos"
        ordering = ["-creado_en"]

    def __str__(self):
        return f"[{self.curso.nombre}] {self.mensaje[:40]}"


@receiver(post_save, sender=User)
def crear_perfil_estudiante(sender, instance, created, **kwargs):
    if created and not instance.is_superuser and not instance.is_staff:
        Estudiante.objects.get_or_create(
            user=instance,
            defaults={"carnet": f"E-{instance.id:04d}", "carrera": "Informática"},
        )
