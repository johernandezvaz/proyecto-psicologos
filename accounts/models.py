import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords

class Psychologist(AbstractUser):
    professional_license = models.CharField(max_length=50, unique=True)
    institution = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    # La cuenta nace inactiva (is_active=False) hasta abrir el enlace del correo (accounts/verification.py).
    email_verified_at = models.DateTimeField('Correo confirmado', null=True, blank=True)
    # Consentimiento del dictado (el audio sale a Google o Microsoft). Por cuenta, no por navegador:
    # se pide una vez y se puede retirar desde el perfil. El historial guarda cuándo se dio o retiró.
    dictation_consent_at = models.DateTimeField('Consentimiento del dictado', null=True, blank=True)
    # El historial nunca copia el hash de la contraseña ni la fecha del último acceso (T10).
    history = HistoricalRecords(excluded_fields=['password', 'last_login'])
    
    # Hacer email único y requerido
    email = models.EmailField(unique=True)
    
    # Usar email como username
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']  # username sigue siendo requerido por AbstractUser

    class Meta:
        verbose_name = 'Psychologist'
        verbose_name_plural = 'Psychologists'

    def __str__(self):
        return f"{self.get_full_name()} - {self.professional_license}"

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = self.email
        super().save(*args, **kwargs)


class EmailRequestLog(models.Model):
    """Base de los límites de envío de correos (recuperación de contraseña, verificación del correo).

    Del correo solo se guarda un HMAC: sirve para contar, no para saber qué direcciones se pidieron
    (incluidas las que no tienen cuenta). Las filas de más de un día se borran solas.
    Cada subclase define sus límites con LIMIT_PER_EMAIL_SETTING y LIMIT_PER_IP_SETTING.
    """
    email_digest = models.CharField(max_length=64, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    WINDOW = timedelta(hours=1)
    RETENTION = timedelta(days=1)
    LIMIT_PER_EMAIL_SETTING = ''
    LIMIT_PER_IP_SETTING = ''

    class Meta:
        abstract = True

    @staticmethod
    def digest(email):
        key = settings.SECRET_KEY.encode()
        return hmac.new(key, email.strip().lower().encode(), hashlib.sha256).hexdigest()

    @classmethod
    def ip_over_limit(cls, ip):
        since = timezone.now() - cls.WINDOW
        return bool(ip) and cls.objects.filter(ip_address=ip, created_at__gte=since).count() \
            >= getattr(settings, cls.LIMIT_PER_IP_SETTING)

    @classmethod
    def register(cls, email, ip):
        """Anota la solicitud. Devuelve False si ese correo ya agotó sus envíos de la última hora."""
        now = timezone.now()
        cls.objects.filter(created_at__lt=now - cls.RETENTION).delete()
        digest = cls.digest(email)
        recent = cls.objects.filter(email_digest=digest, created_at__gte=now - cls.WINDOW).count()
        cls.objects.create(email_digest=digest, ip_address=ip or None)
        return recent < getattr(settings, cls.LIMIT_PER_EMAIL_SETTING)


class PasswordResetRequest(EmailRequestLog):
    """Una solicitud de recuperación de contraseña, para limitar envíos por correo y por IP."""
    LIMIT_PER_EMAIL_SETTING = 'PASSWORD_RESET_LIMIT_PER_EMAIL'
    LIMIT_PER_IP_SETTING = 'PASSWORD_RESET_LIMIT_PER_IP'


class VerificationEmailRequest(EmailRequestLog):
    """Un envío del enlace para confirmar el correo (registro o «Reenviar enlace»)."""
    LIMIT_PER_EMAIL_SETTING = 'EMAIL_VERIFICATION_LIMIT_PER_EMAIL'
    LIMIT_PER_IP_SETTING = 'EMAIL_VERIFICATION_LIMIT_PER_IP'


class RecoveryCode(models.Model):
    """Código de recuperación de un solo uso para la verificación en dos pasos.

    Solo se guarda el SHA-256: cada código tiene 80 bits aleatorios, así que el hash no se puede
    revertir por fuerza bruta y no hace falta un hash lento (que haría lento el inicio de sesión).
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='recovery_codes')
    code_hash = models.CharField(max_length=64, unique=True)
    used_at = models.DateTimeField(null=True, blank=True)

    COUNT = 10
    ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # sin 0/O ni 1/I: se leen y copian sin errores
    LENGTH = 16

    @staticmethod
    def normalize(code):
        return ''.join(ch for ch in (code or '').upper() if ch.isalnum())

    @classmethod
    def hash(cls, code):
        return hashlib.sha256(cls.normalize(code).encode()).hexdigest()

    @classmethod
    def generate_for(cls, user):
        """Reemplaza los códigos del usuario y devuelve los nuevos en claro (solo se muestran una vez)."""
        import secrets
        codes = [''.join(secrets.choice(cls.ALPHABET) for _ in range(cls.LENGTH)) for _ in range(cls.COUNT)]
        cls.objects.filter(user=user).delete()
        cls.objects.bulk_create(cls(user=user, code_hash=cls.hash(code)) for code in codes)
        return ['-'.join(code[i:i + 4] for i in range(0, cls.LENGTH, 4)) for code in codes]

    @classmethod
    def use(cls, user, code):
        """Marca el código como usado. False si no existe, es de otro usuario o ya se usó."""
        if len(cls.normalize(code)) != cls.LENGTH:
            return False
        return bool(cls.objects.filter(user=user, code_hash=cls.hash(code), used_at__isnull=True)
                    .update(used_at=timezone.now()))


class LegalAcceptance(models.Model):
    """Aceptación del aviso de privacidad y los términos: qué versión, cuándo y desde qué IP.
    Una fila por aceptación (no se sobrescribe): queda el registro de cada versión aceptada."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='legal_acceptances')
    version = models.CharField(max_length=40)
    accepted_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-accepted_at']
        indexes = [models.Index(fields=['user', 'version'])]

    def __str__(self):
        return f'Versión {self.version} · {self.accepted_at:%Y-%m-%d %H:%M}'
