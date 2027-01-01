from sqlalchemy import Column, Integer, String

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(255), unique=True, nullable=False)
    # Guarda o hash da senha, nunca a senha em texto puro.
    password = Column(String(255), nullable=False)
