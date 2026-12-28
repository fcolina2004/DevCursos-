from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Curso, Horario, AvisoCurso


class RegistroForm(UserCreationForm):
    first_name = forms.CharField(
        required=True,
        max_length=150,
        label="Nombres",
        error_messages={"required": "Ingresa tus nombres reales."},
    )
    last_name = forms.CharField(
        required=True,
        max_length=150,
        label="Apellidos",
        error_messages={"required": "Ingresa tus apellidos reales."},
    )
    email = forms.EmailField(
        required=True,
        label="Correo electrónico",
        error_messages={
            "required": "Ingresa un correo electrónico.",
            "invalid": "Ingresa una dirección de correo electrónico válida.",
        },
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email"]
        labels = {
            "username": "Nombre de usuario",
        }
        help_texts = {
            "username": "Obligatorio. Máximo 150 caracteres: letras, números y @/./+/-/_.",
        }
        error_messages = {
            "username": {
                "required": "El nombre de usuario es obligatorio.",
                "unique": "Ya existe una cuenta registrada con este nombre de usuario.",
                "invalid": "Ingresa un nombre de usuario válido (sin espacios ni símbolos no permitidos).",
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].widget.attrs.update({"placeholder": "Ej. María Fernanda"})
        self.fields["last_name"].widget.attrs.update({"placeholder": "Ej. Pérez Gómez"})
        self.fields["password1"].label = "Contraseña"
        self.fields["password1"].help_text = (
            "Debe tener al menos 8 caracteres, no ser muy común ni totalmente numérica."
        )
        self.fields["password2"].label = "Confirmar contraseña"
        self.fields["password2"].help_text = "Escribe la misma contraseña para confirmarla."

    def clean_first_name(self):
        val = self.cleaned_data["first_name"].strip()
        if len(val) < 2:
            raise forms.ValidationError("Ingresa un nombre válido (mínimo 2 caracteres).")
        return val

    def clean_last_name(self):
        val = self.cleaned_data["last_name"].strip()
        if len(val) < 2:
            raise forms.ValidationError("Ingresa un apellido válido (mínimo 2 caracteres).")
        return val

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta asociada a este correo electrónico.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class PerfilForm(forms.Form):
    first_name = forms.CharField(
        required=True,
        max_length=150,
        label="Nombres",
        widget=forms.TextInput(attrs={"class": "dc-form-control"}),
    )
    last_name = forms.CharField(
        required=True,
        max_length=150,
        label="Apellidos",
        widget=forms.TextInput(attrs={"class": "dc-form-control"}),
    )
    email = forms.EmailField(
        required=True,
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={"class": "dc-form-control"}),
    )
    carrera = forms.CharField(
        required=True,
        max_length=100,
        label="Carrera / Especialidad",
        widget=forms.TextInput(attrs={"class": "dc-form-control"}),
    )
    foto_url = forms.URLField(
        required=False,
        max_length=500,
        label="URL de foto de perfil (opcional)",
        widget=forms.URLInput(
            attrs={
                "class": "dc-form-control",
                "placeholder": "https://ejemplo.com/mi-avatar.jpg",
            }
        ),
        help_text="Si la dejas vacía, mostraremos un avatar automático con tus iniciales.",
    )

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if self.user:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError("Este correo ya está en uso por otra cuenta.")
        return email


class CursoProfesorForm(forms.ModelForm):
    class Meta:
        model = Curso
        fields = [
            "nombre",
            "descripcion",
            "proposito",
            "cupos_disponibles",
            "imagen",
            "aula_visible",
            "link_meet",
            "contenido_bibliografico",
            "video_youtube",
        ]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "dc-form-control"}),
            "descripcion": forms.Textarea(attrs={"class": "dc-form-control", "rows": 3}),
            "proposito": forms.Textarea(attrs={"class": "dc-form-control", "rows": 2}),
            "cupos_disponibles": forms.NumberInput(attrs={"class": "dc-form-control", "min": 0}),
            "imagen": forms.URLInput(
                attrs={"class": "dc-form-control", "placeholder": "https://images.unsplash.com/..."}
            ),
            "aula_visible": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "link_meet": forms.URLInput(
                attrs={"class": "dc-form-control", "placeholder": "https://meet.google.com/..."}
            ),
            "contenido_bibliografico": forms.URLInput(
                attrs={"class": "dc-form-control", "placeholder": "https://..."}
            ),
            "video_youtube": forms.Textarea(
                attrs={
                    "class": "dc-form-control",
                    "rows": 3,
                    "placeholder": '<iframe src="https://www.youtube.com/embed/..." ...></iframe>',
                }
            ),
        }

    def __init__(self, *args, inscritos_activos=0, **kwargs):
        self.inscritos_activos = inscritos_activos
        super().__init__(*args, **kwargs)

    def clean_cupos_disponibles(self):
        cupos = self.cleaned_data.get("cupos_disponibles")
        if cupos is None or cupos < 0:
            raise forms.ValidationError("Los cupos disponibles no pueden ser negativos.")
        return cupos


class HorarioProfesorForm(forms.ModelForm):
    class Meta:
        model = Horario
        fields = ["dia", "hora_inicio", "hora_fin"]
        widgets = {
            "dia": forms.Select(attrs={"class": "form-select", "style": "min-height: 44px;"}),
            "hora_inicio": forms.TimeInput(attrs={"class": "dc-form-control", "type": "time"}),
            "hora_fin": forms.TimeInput(attrs={"class": "dc-form-control", "type": "time"}),
        }


class AvisoCursoForm(forms.ModelForm):
    class Meta:
        model = AvisoCurso
        fields = ["mensaje"]
        widgets = {
            "mensaje": forms.Textarea(
                attrs={
                    "class": "dc-form-control",
                    "rows": 3,
                    "placeholder": "Ej. Se iniciará clases en 4 minutos. Tengan listo el enlace de Meet.",
                }
            )
        }
        labels = {"mensaje": "Mensaje para todos los inscritos"}
