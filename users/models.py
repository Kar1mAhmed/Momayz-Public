from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import F

from locations.models import Area


class InsufficientCredits(ValueError):
    """Raised when a user's balance cannot cover a charge."""


class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        user = self.model(username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password, **extra_fields):
        extra_fields.update(is_staff=True, is_superuser=True)
        return self.create_user(username, password, **extra_fields)


class User(AbstractBaseUser):
    """
    A passenger (or an admin). Users sign in with their Egyptian phone number,
    which is stored in ``username``. Every user has a prepaid ``credits``
    balance that pays for single trips and monthly packages.
    """

    GENDER_CHOICES = [("M", "Male"), ("F", "Female")]

    username = models.CharField(max_length=11, unique=True)  # phone number, e.g. 01012345678
    name = models.CharField(max_length=255)
    email = models.EmailField(max_length=255, unique=True)
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES)
    city = models.ForeignKey(Area, on_delete=models.PROTECT, null=True, blank=True)
    credits = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    img = models.CharField(max_length=100, blank=True, null=True)

    # Firebase Cloud Messaging token of the device the user last logged in on.
    notification_token = models.CharField(max_length=255, null=True, blank=True)

    is_superuser = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    last_login = models.DateTimeField(verbose_name="last login", auto_now=True)
    date_joined = models.DateTimeField(verbose_name="date joined", auto_now_add=True)

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.username

    @property
    def is_female(self) -> bool:
        return self.gender in ("F", "Female")

    def has_perm(self, perm, obj=None):
        return self.is_superuser

    def has_module_perms(self, app_label):
        return True

    # ------------------------------------------------------------------ #
    # Credits
    # ------------------------------------------------------------------ #
    def deduct_credits(self, amount) -> None:
        """
        Atomically charge ``amount``. The balance check and the update run as
        one conditional UPDATE, so two concurrent bookings can never spend the
        same credits twice.
        """
        amount = Decimal(amount)
        charged = User.objects.filter(pk=self.pk, credits__gte=amount).update(credits=F("credits") - amount)
        if not charged:
            raise InsufficientCredits("Not enough credits.")
        self.refresh_from_db(fields=["credits"])

    def add_credits(self, amount) -> None:
        """Atomically add ``amount`` (top-ups and refunds)."""
        User.objects.filter(pk=self.pk).update(credits=F("credits") + Decimal(amount))
        self.refresh_from_db(fields=["credits"])

    # ------------------------------------------------------------------ #
    # Notifications
    # ------------------------------------------------------------------ #
    def update_notification_token(self, token):
        self.notification_token = token
        self.save(update_fields=["notification_token"])

    def remove_notification_token(self):
        self.update_notification_token(None)

    def send_notification(self, body: str, data: dict | None = None) -> None:
        """Queue a push notification to the user's device, if they have one."""
        if not self.notification_token:
            return
        from .tasks import send_push_notification

        send_push_notification.delay(self.notification_token, body, data)
