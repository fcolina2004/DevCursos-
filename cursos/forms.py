from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class RegistroForm(UserCreationForm):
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
        fields = ["username", "email"]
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
        self.fields["password1"].label = "Contraseña"
        self.fields["password1"].help_text = (
            "Debe tener al menos 8 caracteres, no ser muy común ni totalmente numérica."
        )
        self.fields["password2"].label = "Confirmar contraseña"
        self.fields["password2"].help_text = "Escribe la misma contraseña para confirmarla."

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta asociada a este correo electrónico.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"].strip().lower()
        if commit:
            user.save()
        return user
