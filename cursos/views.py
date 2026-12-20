from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Prefetch
from .forms import RegistroForm
from .models import Curso, Estudiante, Inscripcion, Horario


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    if request.method == "POST":
        form = RegistroForm(request.POST)
        if form.is_valid():
            user = form.save()
            Estudiante.objects.get_or_create(
                user=user,
                defaults={"carnet": f"E-{user.id:04d}", "carrera": "Informática"},
            )
            request.session["mensaje_exito"] = "Cuenta creada correctamente. Ya puedes iniciar sesión."
            return redirect("login")
    else:
        form = RegistroForm()
    return render(request, "cursos/registro.html", {"form": form})


def inicio(request):
    mensaje = request.session.pop("mensaje_exito", None)
    error = request.session.pop("mensaje_error", None)

    estudiante = None
    mis_inscripciones_ids = set()
    mis_horarios_ids = set()

    cursos_qs = Curso.objects.select_related("profesor").prefetch_related("horarios")

    if request.user.is_authenticated:
        estudiante, _ = Estudiante.objects.get_or_create(
            user=request.user,
            defaults={"carnet": f"E-{request.user.id:04d}", "carrera": "Informática"},
        )
        inscripciones_usuario = list(
            Inscripcion.objects.filter(estudiante=estudiante).select_related("horario_elegido", "curso")
        )
        mis_inscripciones_ids = {ins.curso_id for ins in inscripciones_usuario}
        mis_horarios_ids = {
            ins.horario_elegido_id for ins in inscripciones_usuario if ins.horario_elegido_id is not None
        }

        cursos_qs = cursos_qs.prefetch_related(
            Prefetch(
                "inscripciones",
                queryset=Inscripcion.objects.filter(estudiante=estudiante).select_related("horario_elegido"),
            )
        )

    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect("login")

        accion = request.POST.get("accion")
        horario_id = request.POST.get("horario_id")
        inscripcion_id = request.POST.get("inscripcion_id")

        if accion == "cancelar" and inscripcion_id and estudiante:
            with transaction.atomic():
                inscripcion_a_borrar = get_object_or_404(
                    Inscripcion.objects.select_related("curso", "horario_elegido"),
                    id=inscripcion_id,
                    estudiante=estudiante,
                )
                curso = inscripcion_a_borrar.curso
                horario_cancelado = inscripcion_a_borrar.horario_elegido
                inscripcion_a_borrar.delete()

                Curso.objects.filter(pk=curso.pk).update(
                    cupos_disponibles=F("cupos_disponibles") + 1
                )

            dia_texto = horario_cancelado.get_dia_display() if horario_cancelado else "turno"
            hora_texto = (
                f"{horario_cancelado.hora_inicio:%H:%M} - {horario_cancelado.hora_fin:%H:%M}"
                if horario_cancelado
                else ""
            )
            request.session["mensaje_exito"] = (
                f"Has cancelado exitosamente tu turno del {dia_texto} ({hora_texto}) "
                f"para el curso '{curso.nombre}'."
            )
            return redirect("inicio")

        if horario_id and estudiante:
            horario_elegido = get_object_or_404(
                Horario.objects.select_related("curso"),
                id=horario_id,
            )
            curso = horario_elegido.curso

            try:
                with transaction.atomic():
                    if Inscripcion.objects.filter(
                        estudiante=estudiante,
                        horario_elegido=horario_elegido,
                    ).exists():
                        request.session["mensaje_error"] = (
                            f"Ya estás inscrito en este bloque horario "
                            f"({horario_elegido.get_dia_display()} {horario_elegido.hora_inicio:%H:%M} - {horario_elegido.hora_fin:%H:%M})."
                        )
                        return redirect("inicio")

                    actualizados = Curso.objects.filter(
                        pk=curso.pk,
                        cupos_disponibles__gt=0,
                    ).update(cupos_disponibles=F("cupos_disponibles") - 1)

                    if actualizados == 0:
                        request.session["mensaje_error"] = "Lo sentimos, este curso ya no tiene cupos disponibles."
                        return redirect("inicio")

                    inscripcion = Inscripcion(
                        estudiante=estudiante,
                        curso=curso,
                        horario_elegido=horario_elegido,
                    )
                    inscripcion.save()

                request.session["mensaje_exito"] = (
                    f"¡Inscripción exitosa en {curso.nombre} para el "
                    f"{horario_elegido.get_dia_display()} ({horario_elegido.hora_inicio:%H:%M} - {horario_elegido.hora_fin:%H:%M})!"
                )
            except (ValidationError, IntegrityError) as e:
                if isinstance(e, ValidationError):
                    msg = e.messages[0] if getattr(e, "messages", None) else str(e)
                else:
                    msg = "Ya estás inscrito en este bloque horario."
                request.session["mensaje_error"] = msg

            return redirect("inicio")

    cursos = list(cursos_qs)

    return render(
        request,
        "cursos/inicio.html",
        {
            "cursos": cursos,
            "mensaje": mensaje,
            "error": error,
            "mis_inscripciones_ids": mis_inscripciones_ids,
            "mis_horarios_ids": mis_horarios_ids,
        },
    )
