"""Temporary script: confirms Python can connect to PostgreSQL."""
from sqlalchemy import text

from app.database.session import engine

with engine.connect() as conn:
    version = conn.execute(text("SELECT version()")).scalar()
    user = conn.execute(text("SELECT current_user")).scalar()
    database = conn.execute(text("SELECT current_database()")).scalar()

print("Connected to PostgreSQL")
print("User:    ", user)
print("Database:", database)
print("Version: ", version)