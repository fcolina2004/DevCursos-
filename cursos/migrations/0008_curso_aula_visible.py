from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cursos", "/0007_alter_curso_video_youtube"),
    ]

    operations = [
        migrations.AddField(
            model_name="curso",
            name="aula_visible",
            field=models.BooleanField(
                default=True,
                help_text="Si está desactivado, los estudiantes verán 'Contenido disponible próximamente'.",
                verbose_name="Aula virtual visible",
            ),
        ),
    ]
