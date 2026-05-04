from enum import Enum


class UserRole(str, Enum):
    """Роли пользователя в системе"""
    OWNER = "owner"       # Владелец компании
    ADMIN = "admin"       # Администратор
    MANAGER = "manager"   # Менеджер
    EMPLOYEE = "employee" # Сотрудник
