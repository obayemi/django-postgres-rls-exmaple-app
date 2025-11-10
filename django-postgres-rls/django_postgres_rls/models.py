"""
Django PostgreSQL Row-Level Security (RLS) Models and Policy Configuration.

This module provides model mixins and dataclasses for defining RLS policies
declaratively in Django model Meta classes.
"""

from dataclasses import dataclass
from typing import Optional, Union, List
from django.db import models
from django.db.models import Q


class RlsUser:
    """
    Mixin for User models to define their PostgreSQL role.

    When this mixin is added to a User model and the `get_postgres_role()` method
    is implemented, the PostgresRLSMiddleware will automatically call this method
    to determine the user's PostgreSQL role, eliminating the need to override
    `extract_role()` in the middleware.

    Example:
        from django.contrib.auth.models import AbstractUser
        from django_postgres_rls import RlsUser

        class User(RlsUser, AbstractUser):
            organization = models.ForeignKey(Organization, on_delete=models.CASCADE)

            def get_postgres_role(self):
                '''Return the PostgreSQL role for this user.'''
                if self.is_superuser:
                    return 'app_superuser'
                elif self.is_staff:
                    return 'app_staff'
                elif self.organization.is_premium:
                    return 'app_premium_user'
                return 'app_user'
    """

    def get_postgres_role(self) -> Optional[str]:
        """
        Return the PostgreSQL role for this user.

        This method should be overridden in your User model to return the
        appropriate PostgreSQL role name based on user attributes.

        Returns:
            PostgreSQL role name (e.g., 'app_user', 'app_staff', 'app_superuser'),
            or None if no role should be set.

        Example:
            def get_postgres_role(self):
                if self.is_superuser:
                    return 'app_superuser'
                elif self.is_staff:
                    return 'app_staff'
                return 'app_user'
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} must implement get_postgres_role() method "
            "to return the PostgreSQL role for this user."
        )


# Constants for policy commands
class PolicyCommand:
    """Constants for PostgreSQL RLS policy commands."""
    ALL = 'ALL'
    SELECT = 'SELECT'
    INSERT = 'INSERT'
    UPDATE = 'UPDATE'
    DELETE = 'DELETE'


# Constants for policy mode
class PolicyMode:
    """Constants for PostgreSQL RLS policy modes."""
    RESTRICTIVE = 'RESTRICTIVE'
    PERMISSIVE = 'PERMISSIVE'


@dataclass
class RlsPolicy:
    """
    Configuration for a PostgreSQL Row-Level Security policy.

    This dataclass defines the structure of an RLS policy that can be
    attached to a Django model via the Meta.rls_policies attribute.

    Args:
        to: PostgreSQL role name (optional). If not specified, the policy
            applies to PUBLIC (all roles).
        for_: Policy command (ALL, SELECT, INSERT, UPDATE, DELETE).
            Defaults to PolicyCommand.ALL.
        using: USING clause expression. Can be either:
            - A Django Q object (will be converted to SQL WHERE clause)
            - A raw SQL string expression
            This defines which rows are visible/accessible.
        mode: Policy mode (RESTRICTIVE or PERMISSIVE). Optional.
            - RESTRICTIVE: Row must pass all RESTRICTIVE policies
            - PERMISSIVE: Row must pass at least one PERMISSIVE policy
        with_check: WITH CHECK clause expression (optional). Can be either:
            - A Django Q object (will be converted to SQL WHERE clause)
            - A raw SQL string expression
            This defines which rows can be inserted/updated.
            If not specified, the USING expression is used.

    Example:
        RlsPolicy(
            to='app_user',
            for_=PolicyCommand.SELECT,
            using=Q(owner_id=F('current_user_id'))
        )

        RlsPolicy(
            to='app_user',
            for_=PolicyCommand.INSERT,
            using='true',
            with_check="owner_id = current_setting('app.current_user_id')::int"
        )
    """
    using: Optional[Union[Q, str]] = None
    to: Optional[str] = None
    for_: str = PolicyCommand.ALL
    mode: Optional[str] = None
    with_check: Optional[Union[Q, str]] = None

    def __post_init__(self):
        """Validate policy configuration."""
        # Validate for_ is a valid command
        valid_commands = {
            PolicyCommand.ALL,
            PolicyCommand.SELECT,
            PolicyCommand.INSERT,
            PolicyCommand.UPDATE,
            PolicyCommand.DELETE
        }
        if self.for_ not in valid_commands:
            raise ValueError(
                f"Invalid policy command '{self.for_}'. "
                f"Must be one of: {', '.join(valid_commands)}"
            )

        # Validate mode if specified
        if self.mode is not None:
            valid_modes = {PolicyMode.RESTRICTIVE, PolicyMode.PERMISSIVE}
            if self.mode not in valid_modes:
                raise ValueError(
                    f"Invalid policy mode '{self.mode}'. "
                    f"Must be one of: {', '.join(valid_modes)}"
                )


class RLSModel(models.Model):
    """
    Abstract model mixin for defining Row-Level Security policies.

    This mixin enables declarative RLS policy definition through a class
    attribute named 'rls_policies'. Policies are defined as a list of
    RlsPolicy dataclass instances.

    Example usage:
        class Document(RLSModel, models.Model):
            title = models.CharField(max_length=200)
            owner_id = models.IntegerField()
            is_public = models.BooleanField(default=False)

            # Define RLS policies as a class attribute
            rls_policies = [
                # Users can only see their own documents or public ones
                RlsPolicy(
                    to='app_user',
                    for_=PolicyCommand.SELECT,
                    using=Q(owner_id=F('current_user_id')) | Q(is_public=True)
                ),
                # Users can only insert documents with themselves as owner
                RlsPolicy(
                    to='app_user',
                    for_=PolicyCommand.INSERT,
                    using='true',
                    with_check="owner_id = current_setting('app.current_user_id')::int"
                ),
                # Users can only update their own documents
                RlsPolicy(
                    to='app_user',
                    for_=PolicyCommand.UPDATE,
                    using="owner_id = current_setting('app.current_user_id')::int"
                ),
                # Superusers can see all documents
                RlsPolicy(
                    to='app_superuser',
                    for_=PolicyCommand.ALL,
                    using='true',
                    mode=PolicyMode.PERMISSIVE
                )
            ]

            class Meta:
                db_table = 'documents'

    Methods:
        get_rls_policies(): Class method to retrieve the list of RLS policies
            defined as a class attribute.
        get_policy_sql(policy_name_prefix): Class method to generate SQL
            statements for creating the RLS policies.
    """

    class Meta:
        abstract = True

    @classmethod
    def get_rls_policies(cls) -> List[RlsPolicy]:
        """
        Retrieve the RLS policies defined in the model.

        RLS policies should be defined as a class attribute named 'rls_policies'.

        Returns:
            List[RlsPolicy]: List of RLS policy configurations, or empty list
                if no policies are defined.
        """
        # Check for class attribute
        if hasattr(cls, 'rls_policies') and cls.rls_policies is not None:
            policies = cls.rls_policies
            if not isinstance(policies, list):
                return []
            return policies

        return []

    @classmethod
    def get_table_name(cls) -> str:
        """
        Get the database table name for this model.

        Returns:
            str: The database table name (including app label if db_table not set).
        """
        return cls._meta.db_table

    @classmethod
    def _q_to_sql(cls, q_object: Q) -> str:
        """
        Convert a Django Q object to a SQL WHERE clause expression.

        This uses Django's query compiler to generate the SQL.

        Args:
            q_object: Django Q object to convert

        Returns:
            str: SQL WHERE clause expression
        """
        from django.db.models.sql import Query
        from django.db.models.sql.where import WhereNode

        # Create a query for this model
        query = Query(cls)
        where = query.build_where(q_object)

        # Get the SQL compiler
        compiler = query.get_compiler(using='default')

        # Generate SQL from the where clause
        sql, params = compiler.compile(where)

        # Replace %s placeholders with actual values
        # Note: This is a simplified approach; in production you may want
        # to handle this differently for safety
        if params:
            sql = sql % tuple(
                f"'{p}'" if isinstance(p, str) else str(p)
                for p in params
            )

        return sql

    @classmethod
    def get_policy_sql(cls, policy_name_prefix: Optional[str] = None) -> List[str]:
        """
        Generate SQL statements for creating RLS policies defined on this model.

        Args:
            policy_name_prefix: Optional prefix for policy names. If not provided,
                uses the model's table name.

        Returns:
            List[str]: List of SQL CREATE POLICY statements

        Example:
            statements = MyModel.get_policy_sql()
            for stmt in statements:
                cursor.execute(stmt)
        """
        policies = cls.get_rls_policies()
        table_name = cls.get_table_name()

        if policy_name_prefix is None:
            policy_name_prefix = table_name

        sql_statements = []

        for idx, policy in enumerate(policies):
            # Generate a unique policy name
            policy_name = f"{policy_name_prefix}_policy_{idx}"

            # Start building the CREATE POLICY statement
            sql_parts = [f"CREATE POLICY {policy_name}"]
            sql_parts.append(f"ON {table_name}")

            # Add mode if specified
            if policy.mode:
                sql_parts.append(f"AS {policy.mode}")

            # Add command
            sql_parts.append(f"FOR {policy.for_}")

            # Add role if specified
            if policy.to:
                sql_parts.append(f"TO {policy.to}")
            else:
                sql_parts.append("TO PUBLIC")

            # Add USING clause
            if policy.using:
                if isinstance(policy.using, Q):
                    using_sql = cls._q_to_sql(policy.using)
                else:
                    using_sql = policy.using
                sql_parts.append(f"USING ({using_sql})")

            # Add WITH CHECK clause if specified
            if policy.with_check:
                if isinstance(policy.with_check, Q):
                    with_check_sql = cls._q_to_sql(policy.with_check)
                else:
                    with_check_sql = policy.with_check
                sql_parts.append(f"WITH CHECK ({with_check_sql})")

            # Join all parts with newlines for readability
            sql_statement = "\n  ".join(sql_parts) + ";"
            sql_statements.append(sql_statement)

        return sql_statements
