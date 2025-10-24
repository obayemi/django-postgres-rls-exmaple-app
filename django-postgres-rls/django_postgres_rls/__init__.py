"""
Django PostgreSQL Row-Level Security (RLS) Middleware

A Django middleware package for implementing PostgreSQL Row-Level Security
using role switching (SET ROLE) to enforce access control at the database level.
"""

__version__ = "0.1.0"

from .middleware import PostgresRLSMiddleware

__all__ = ["PostgresRLSMiddleware"]
