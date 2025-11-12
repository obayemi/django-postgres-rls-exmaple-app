import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django_postgres_rls import (
    CurrentUserId,
    PolicyCommand,
    RLSModel,
    RlsPolicy,
    RlsUser,
)


class UserManager(BaseUserManager):
    """
    Custom user manager where email is the unique identifier
    instead of username.
    """

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class User(RlsUser, RLSModel, AbstractUser):
    """
    Custom User model that uses email as the primary identifier
    instead of username.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField("email address", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def get_postgres_role(self):
        """
        Return the PostgreSQL role for this user.

        Superusers get 'app_superuser' role, all other users get 'app_user' role.
        """
        if self.is_superuser:
            return "app_superuser"
        return "app_user"

    # RLS Policies using django-postgres-rls (defined as class attribute)
    rls_policies = [
        # Superusers have full access to all users
        RlsPolicy(
            role_name="app_superuser",
            command=PolicyCommand.ALL,
            using="true",
        ),
        # Regular users can only see themselves
        RlsPolicy(
            role_name="app_user",
            command=PolicyCommand.SELECT,
            using=Q(id=CurrentUserId(output_field=models.UUIDField())),
        ),
        # Regular users can only update themselves
        RlsPolicy(
            role_name="app_user",
            command=PolicyCommand.UPDATE,
            using=Q(id=CurrentUserId(output_field=models.UUIDField())),
            with_check=Q(id=CurrentUserId(output_field=models.UUIDField())),
        ),
    ]

    class Meta:
        db_table = "users"
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        return self.email
