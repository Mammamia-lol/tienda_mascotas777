from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Mascota(models.Model):
    nombre = models.CharField(max_length=100, verbose_name="Nombre de la Mascota")
    especie = models.CharField(max_length=50, help_text="Ej: Perro, Gato, Ave")
    raza = models.CharField(max_length=50, blank=True, null=True)
    edad = models.PositiveIntegerField(help_text="Edad en años")
    precio = models.IntegerField(validators=[MinValueValidator(1)], help_text="Precio mayor a 0")
    stock = models.IntegerField(validators=[MinValueValidator(0)], help_text="Stock no puede ser negativo")

    def __str__(self):
        return f"{self.nombre} - {self.especie}"


class SesionUsuario(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sesiones_jwt",
    )
    session_key = models.CharField(max_length=120, blank=True, null=True)
    refresh_jti = models.CharField(max_length=255, unique=True)
    access_jti = models.CharField(max_length=255, blank=True, null=True)
    user_agent = models.CharField(max_length=255, blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    activa = models.BooleanField(default=True)
    revocada = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    expira_en = models.DateTimeField()

    class Meta:
        ordering = ["-creada_en"]
        verbose_name = "Sesión de usuario"
        verbose_name_plural = "Sesiones de usuario"

    @property
    def esta_vigente(self):
        return self.activa and (not self.revocada) and (timezone.now() < self.expira_en)

    def revocar(self):
        self.activa = False
        self.revocada = True
        self.save(update_fields=["activa", "revocada", "actualizada_en"])

    def __str__(self):
        estado = "Activa" if self.esta_vigente else "Inactiva/Revocada"
        return f"{self.usuario.username} - {estado} ({self.refresh_jti[:8]})"