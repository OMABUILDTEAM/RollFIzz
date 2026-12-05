from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base. Schema comes from supabase/migrations, never create_all()."""
