from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.signals import user_logged_out
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Prefetch
from django.dispatch import receiver
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localtime
from django.views.decorators.http import require_POST

from .decorators import obtener_profesor_activo, profesor_requerido
from .forms import (
    AvisoCursoForm,
    CursoProfesorForm,
    HorarioProfesorForm,
    PerfilForm,
    RegistroForm,
)
from .models import AvisoCurso, Curso, Estudiante, Horario, Inscripcion

PRESENCIA_TTL_SEGUNDOS = 30


def _clave_presencia(curso_id, estudiante_id):
    return f"devcursos:presencia:c{curso_id}:e{estudiante_id}"


def _obtener_estudiante(user):
    try:
        return user.estudiante
    except Estudiante.DoesNotExist:
        estudiante, _ = Estudiante.objects.get_or_create(
            user=user,
            defaults={"carnet": f"E-{user.id:04d}", "carrera": "Informática"},
        )
        return estudiante


@receiver(user_logged_out)
def limpiar_presencia_al_salir(sender, request, user, **kwargs):
    """Elimina de inmediato la presencia en caché cuando el estudiante cierra sesión."""
    if not user or not user.is_authenticated:
        return
    try:
        estudiante = user.estudiante
    except Estudiante.DoesNotExist:
        return

    cursos_ids = Inscripcion.objects.filter(estudiante=estudiante).values_list("curso_id", flat=True)
    claves = [_clave_presencia(cid, estudiante.id) for cid in cursos_ids]
    if claves:
        cache.delete_many(claves)


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    if request.method == "POST":
        form = RegistroForm(request.POST)
        if form.is_valid():
            form.save()
            request.session["mensaje_exito"] = "Cuenta creada correctamente. Ya puedes iniciar sesión."
            return redirect("login")
    else:
        form = RegistroForm()
    return render(request, "registro.html", {"form": form})


def inicio(request):
    mensaje = request.session.pop("mensaje_exito", None)
    error = request.session.pop("mensaje_error", None)

    estudiante = None
    es_profesor_activo = False
    mis_inscripciones_ids = set()
    mis_horarios_ids = set()

    cursos_qs = Curso.objects.select_related("profesor").prefetch_related(
        "horarios",
        Prefetch(
            "avisos",
            queryset=AvisoCurso.objects.select_related("profesor").order_by("-creado_en"),
        ),
    )

    if request.user.is_authenticated:
        es_profesor_activo = obtener_profesor_activo(request.user) is not None
        estudiante = _obtener_estudiante(request.user)

        if request.method == "POST":
            accion = request.POST.get("accion")
            horario_id = request.POST.get("horario_id")
            inscripcion_id = request.POST.get("inscripcion_id")

            if accion == "cancelar" and inscripcion_id:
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

            if horario_id:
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

        cursos_qs = cursos_qs.prefetch_related(
            Prefetch(
                "inscripciones",
                queryset=Inscripcion.objects.filter(estudiante=estudiante).select_related("horario_elegido"),
                to_attr="mis_inscripciones",
            )
        )
    elif request.method == "POST":
        return redirect("login")

    cursos = list(cursos_qs)
    if estudiante:
        for c in cursos:
            for ins in getattr(c, "mis_inscripciones", []):
                mis_inscripciones_ids.add(c.id)
                if ins.horario_elegido_id:
                    mis_horarios_ids.add(ins.horario_elegido_id)

    return render(
        request,
        "inicio.html",
        {
            "cursos": cursos,
            "mensaje": mensaje,
            "error": error,
            "mis_inscripciones_ids": mis_inscripciones_ids,
            "mis_horarios_ids": mis_horarios_ids,
            "es_profesor_activo": es_profesor_activo,
            "estudiante_actual": estudiante,
        },
    )


@login_required
def perfil(request):
    estudiante = _obtener_estudiante(request.user)
    es_profesor_activo = obtener_profesor_activo(request.user) is not None
    mensaje = request.session.pop("mensaje_exito", None)
    error = request.session.pop("mensaje_error", None)

    initial_perfil = {
        "first_name": request.user.first_name,
        "last_name": request.user.last_name,
        "email": request.user.email,
        "carrera": estudiante.carrera,
        "foto_url": estudiante.foto_url or "",
    }

    perfil_form = PerfilForm(initial=initial_perfil, user=request.user)
    password_form = PasswordChangeForm(user=request.user)

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "actualizar_perfil":
            perfil_form = PerfilForm(request.POST, user=request.user)
            if perfil_form.is_valid():
                with transaction.atomic():
                    request.user.first_name = perfil_form.cleaned_data["first_name"].strip()
                    request.user.last_name = perfil_form.cleaned_data["last_name"].strip()
                    request.user.email = perfil_form.cleaned_data["email"]
                    request.user.save(update_fields=["first_name", "last_name", "email"])

                    estudiante.carrera = perfil_form.cleaned_data["carrera"].strip()
                    estudiante.foto_url = perfil_form.cleaned_data["foto_url"].strip() or None
                    estudiante.save(update_fields=["carrera", "foto_url"])

                request.session["mensaje_exito"] = "Tu perfil se actualizó correctamente."
                return redirect("perfil")
        elif accion == "cambiar_password":
            password_form = PasswordChangeForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                request.session["mensaje_exito"] = "Tu contraseña ha sido actualizada."
                return redirect("perfil")
            else:
                error = "Revisa los campos de contraseña e intenta nuevamente."

    return render(
        request,
        "perfil.html",
        {
            "perfil_form": perfil_form,
            "password_form": password_form,
            "estudiante": estudiante,
            "es_profesor_activo": es_profesor_activo,
            "mensaje": mensaje,
            "error": error,
        },
    )


@login_required
@require_POST
def aula_latido(request, curso_id):
    estudiante = _obtener_estudiante(request.user)
    curso = get_object_or_404(Curso, id=curso_id)

    esta_inscrito = Inscripcion.objects.filter(
        estudiante=estudiante,
        curso=curso,
    ).exists()
    if not esta_inscrito:
        return JsonResponse({"ok": False}, status=403)

    if not curso.aula_visible:
        cache.delete(_clave_presencia(curso_id, estudiante.id))
        return JsonResponse({"ok": True, "aula_visible": False})

    cache.set(_clave_presencia(curso_id, estudiante.id), True, timeout=PRESENCIA_TTL_SEGUNDOS)

    avisos_qs = (
        AvisoCurso.objects.filter(curso_id=curso_id)
        .select_related("profesor")
        .order_by("-creado_en")[:10]
    )
    avisos_data = [
        {
            "id": a.id,
            "mensaje": a.mensaje,
            "profesor": a.profesor.nombre if a.profesor else "Profesor",
            "fecha": localtime(a.creado_en).strftime("%d/%m/%Y %H:%M") if a.creado_en else "",
        }
        for a in avisos_qs
    ]

    return JsonResponse(
        {
            "ok": True,
            "aula_visible": True,
            "avisos": avisos_data,
            "contenido": {
                "descripcion": curso.descripcion,
                "proposito": curso.proposito or "",
                "link_meet": curso.link_meet or "",
                "contenido_bibliografico": curso.contenido_bibliografico or "",
                "video_youtube": curso.video_youtube or "",
            },
        }
    )


@login_required
@require_POST
def aula_salir(request, curso_id):
    estudiante = _obtener_estudiante(request.user)
    cache.delete(_clave_presencia(curso_id, estudiante.id))
    return JsonResponse({"ok": True})


# =====================================================================
# APARTADO DE PROFESORES (/profesor/) - AISLADO DE /admin/
# =====================================================================

@profesor_requerido
def profesor_panel(request):
    profesor = request.profesor_actual
    mensaje = request.session.pop("mensaje_exito", None)
    error = request.session.pop("mensaje_error", None)

    cursos = (
        Curso.objects.filter(profesor=profesor)
        .annotate(
            total_inscritos=Count("inscripciones", distinct=True),
            total_horarios=Count("horarios", distinct=True),
        )
        .order_by("nombre")
    )

    return render(
        request,
        "profesor/panel.html",
        {
            "profesor": profesor,
            "cursos": cursos,
            "es_profesor_activo": True,
            "mensaje": mensaje,
            "error": error,
        },
    )


@profesor_requerido
def profesor_curso_crear(request):
    profesor = request.profesor_actual
    if request.method == "POST":
        form = CursoProfesorForm(request.POST)
        if form.is_valid():
            curso = form.save(commit=False)
            curso.profesor = profesor
            curso.save()
            request.session["mensaje_exito"] = f"Curso '{curso.nombre}' creado correctamente."
            return redirect("profesor_panel")
    else:
        form = CursoProfesorForm()

    return render(
        request,
        "profesor/curso_form.html",
        {
            "form": form,
            "titulo": "Crear nueva materia",
            "es_edicion": False,
            "es_profesor_activo": True,
        },
    )


@profesor_requerido
def profesor_curso_editar(request, curso_id):
    profesor = request.profesor_actual
    curso = get_object_or_404(Curso, id=curso_id, profesor=profesor)
    inscritos_activos = Inscripcion.objects.filter(curso=curso).count()

    if request.method == "POST":
        form = CursoProfesorForm(request.POST, instance=curso, inscritos_activos=inscritos_activos)
        if form.is_valid():
            form.save()
            request.session["mensaje_exito"] = f"Cambios guardados en '{curso.nombre}'."
            return redirect("profesor_panel")
    else:
        form = CursoProfesorForm(instance=curso, inscritos_activos=inscritos_activos)

    return render(
        request,
        "profesor/curso_form.html",
        {
            "form": form,
            "curso": curso,
            "inscritos_activos": inscritos_activos,
            "titulo": f"Editar · {curso.nombre}",
            "es_edicion": True,
            "es_profesor_activo": True,
        },
    )


@profesor_requerido
def profesor_horarios(request, curso_id):
    profesor = request.profesor_actual
    curso = get_object_or_404(Curso, id=curso_id, profesor=profesor)
    mensaje = request.session.pop("mensaje_exito", None)
    error = request.session.pop("mensaje_error", None)

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "eliminar":
            horario_id = request.POST.get("horario_id")
            horario = get_object_or_404(Horario, id=horario_id, curso=curso)
            if horario.inscripciones.exists():
                request.session["mensaje_error"] = (
                    "No puedes eliminar un bloque horario que ya tiene estudiantes inscritos."
                )
            else:
                horario.delete()
                request.session["mensaje_exito"] = "Bloque horario eliminado."
            return redirect("profesor_horarios", curso_id=curso.id)

        form = HorarioProfesorForm(request.POST)
        if form.is_valid():
            horario = form.save(commit=False)
            horario.curso = curso
            try:
                horario.full_clean()
                horario.save()
                request.session["mensaje_exito"] = "Bloque horario agregado correctamente."
                return redirect("profesor_horarios", curso_id=curso.id)
            except ValidationError as e:
                error = e.messages[0] if getattr(e, "messages", None) else str(e)
    else:
        form = HorarioProfesorForm()

    horarios = curso.horarios.annotate(total_inscritos=Count("inscripciones")).order_by("dia", "hora_inicio")

    return render(
        request,
        "profesor/horarios.html",
        {
            "curso": curso,
            "horarios": horarios,
            "form": form,
            "mensaje": mensaje,
            "error": error,
            "es_profesor_activo": True,
        },
    )


@profesor_requerido
def profesor_inscritos(request, curso_id):
    profesor = request.profesor_actual
    curso = get_object_or_404(Curso, id=curso_id, profesor=profesor)
    mensaje = request.session.pop("mensaje_exito", None)
    error = request.session.pop("mensaje_error", None)

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "publicar_aviso":
            aviso_form = AvisoCursoForm(request.POST)
            if aviso_form.is_valid():
                aviso = aviso_form.save(commit=False)
                aviso.curso = curso
                aviso.profesor = profesor
                aviso.save()
                request.session["mensaje_exito"] = "Aviso publicado en el aula virtual."
                return redirect("profesor_inscritos", curso_id=curso.id)
        elif accion == "eliminar_aviso":
            aviso_id = request.POST.get("aviso_id")
            aviso = get_object_or_404(AvisoCurso, id=aviso_id, curso=curso, profesor=profesor)
            aviso.delete()
            request.session["mensaje_exito"] = "Aviso eliminado."
            return redirect("profesor_inscritos", curso_id=curso.id)
    else:
        aviso_form = AvisoCursoForm()

    inscripciones = list(
        Inscripcion.objects.filter(curso=curso)
        .select_related("estudiante__user", "horario_elegido")
        .order_by("estudiante__user__first_name", "estudiante__user__username")
    )

    claves = [_clave_presencia(curso.id, ins.estudiante_id) for ins in inscripciones]
    estados_en_linea = cache.get_many(claves) if claves else {}

    lista_alumnos = []
    conectados_count = 0
    for ins in inscripciones:
        en_linea = bool(estados_en_linea.get(_clave_presencia(curso.id, ins.estudiante_id), False))
        if en_linea:
            conectados_count += 1
        lista_alumnos.append({"inscripcion": ins, "en_linea": en_linea})

    avisos = AvisoCurso.objects.filter(curso=curso).select_related("profesor")[:20]

    return render(
        request,
        "profesor/inscritos.html",
        {
            "curso": curso,
            "lista_alumnos": lista_alumnos,
            "conectados_count": conectados_count,
            "aviso_form": aviso_form,
            "avisos": avisos,
            "mensaje": mensaje,
            "error": error,
            "es_profesor_activo": True,
        },
    )


@profesor_requerido
def profesor_presencia_json(request, curso_id):
    profesor = request.profesor_actual
    curso = get_object_or_404(Curso, id=curso_id, profesor=profesor)
    inscripciones = list(
        Inscripcion.objects.filter(curso=curso).values_list("id", "estudiante_id")
    )
    claves = [_clave_presencia(curso.id, est_id) for _, est_id in inscripciones]
    estados_cache = cache.get_many(claves) if claves else {}

    estados = {}
    conectados_count = 0
    for ins_id, est_id in inscripciones:
        en_linea = bool(estados_cache.get(_clave_presencia(curso.id, est_id), False))
        if en_linea:
            conectados_count += 1
        estados[str(ins_id)] = en_linea

    return JsonResponse({"conectados_count": conectados_count, "estados": estados})


@profesor_requerido
@require_POST
def profesor_toggle_aula(request, curso_id):
    profesor = request.profesor_actual
    curso = get_object_or_404(Curso, id=curso_id, profesor=profesor)
    curso.aula_visible = not curso.aula_visible
    curso.save(update_fields=["aula_visible"])
    estado = "visible" if curso.aula_visible else "oculta"
    request.session["mensaje_exito"] = f"El aula virtual de '{curso.nombre}' ahora está {estado}."
    return redirect("profesor_panel")
