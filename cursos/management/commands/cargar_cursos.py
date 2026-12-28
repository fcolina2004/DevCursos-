from datetime import time
from django.core.management.base import BaseCommand
from cursos.models import Curso, Horario, Profesor


class Command(BaseCommand):
    help = "Carga los 6 cursos principales de DevCursos sin duplicarlos"

    def handle(self, *args, **options):
        profesor, _ = Profesor.objects.get_or_create(
            email="profesor@devcursos.com",
            defaults={
                "nombre": "Ing. Carlos Mendoza",
                "especialidad": "Desarrollo de Software y Tecnología",
                "activo": True,
            },
        )

        cursos_data = [
            {
                "nombre": "Tendencias de la WEB",
                "imagen": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?auto=format&fit=crop&w=800&q=80",
                "descripcion": "Explora las tecnologías emergentes de la web moderna: arquitecturas actuales, inteligencia artificial aplicada, nube y estándares de la industria.",
                "proposito": "Mantenerte actualizado con las herramientas y tendencias más demandadas en el ecosistema web.",
                "horarios": [
                    ("LUN", time(18, 0), time(20, 0)),
                    ("MIE", time(18, 0), time(20, 0)),
                ],
            },
            {
                "nombre": "Programación",
                "imagen": "https://images.unsplash.com/photo-1461749280684-dccba630e2f6?auto=format&fit=crop&w=800&q=80",
                "descripcion": "Domina la lógica algorítmica, variables, estructuras de control, funciones y programación orientada a objetos mediante ejercicios prácticos.",
                "proposito": "Construir una base sólida para resolver problemas reales escribiendo código limpio y eficiente.",
                "horarios": [
                    ("MAR", time(16, 0), time(18, 0)),
                    ("JUE", time(16, 0), time(18, 0)),
                ],
            },
            {
                "nombre": "Herramientas Multimedia",
                "imagen": "https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?auto=format&fit=crop&w=800&q=80",
                "descripcion": "Integración y edición de audio, video, gráficos interactivos y optimización de recursos visuales para proyectos digitales.",
                "proposito": "Crear y optimizar contenido multimedia profesional para entornos web y presentaciones interactivas.",
                "horarios": [
                    ("VIE", time(18, 0), time(20, 0)),
                    ("SAB", time(11, 0), time(13, 0)),
                ],
            },
            {
                "nombre": "Bases de Datos",
                "imagen": "https://images.unsplash.com/photo-1544383835-bda2bc66a55d?auto=format&fit=crop&w=800&q=80",
                "descripcion": "Diseño de modelos relacionales, normalización, consultas SQL avanzadas y administración práctica con PostgreSQL.",
                "proposito": "Estructurar, proteger y consultar información de forma eficiente en aplicaciones de producción.",
                "horarios": [
                    ("MAR", time(18, 0), time(20, 0)),
                    ("JUE", time(18, 0), time(20, 0)),
                ],
            },
            {
                "nombre": "Estructura de Datos",
                "imagen": "https://images.unsplash.com/photo-1524178232363-1fb2b075b655?auto=format&fit=crop&w=800&q=80",
                "descripcion": "Implementación de listas enlazadas, pilas, colas, árboles, grafos y análisis de complejidad algorítmica.",
                "proposito": "Optimizar el rendimiento y la organización de datos en sistemas de software complejos.",
                "horarios": [
                    ("MIE", time(16, 0), time(18, 0)),
                    ("SAB", time(9, 0), time(11, 0)),
                ],
            },
            {
                "nombre": "Desarrollo WEB",
                "imagen": "https://images.unsplash.com/photo-1515879218367-8466d910aaa4?auto=format&fit=crop&w=800&q=80",
                "descripcion": "Creación de aplicaciones web completas combinando HTML, CSS, JavaScript, Python y Django conectados a bases de datos reales.",
                "proposito": "Diseñar, programar y desplegar sitios y plataformas web funcionales desde cero.",
                "horarios": [
                    ("LUN", time(16, 0), time(18, 0)),
                    ("VIE", time(16, 0), time(18, 0)),
                ],
            },
        ]

        for data in cursos_data:
            curso, creado = Curso.objects.get_or_create(
                nombre=data["nombre"],
                defaults={
                    "descripcion": data["descripcion"],
                    "proposito": data["proposito"],
                    "profesor": profesor,
                    "imagen": data["imagen"],
                    "cupos_disponibles": 20,
                    "aula_visible": True,
                },
            )
            if creado:
                for dia, inicio, fin in data["horarios"]:
                    Horario.objects.get_or_create(
                        curso=curso,
                        dia=dia,
                        hora_inicio=inicio,
                        hora_fin=fin,
                    )

        self.stdout.write(self.style.SUCCESS("Los 6 cursos principales fueron cargados correctamente."))
