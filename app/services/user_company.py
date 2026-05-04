from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import User, Company, CompanyMember
from app.core.enums import UserRole
from app.services.auth import get_password_hash


class UserService:
    """Сервис для работы с пользователями"""
    
    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> Optional[User]:
        result = await db.execute(select(User).filter(User.email == email))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
        result = await db.execute(select(User).filter(User.id == user_id))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, email: str, password: str, full_name: Optional[str] = None) -> User:
        user = User(
            email=email,
            password_hash=get_password_hash(password),
            full_name=full_name
        )
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user


class CompanyService:
    """Сервис для работы с компаниями"""
    
    @staticmethod
    async def get_by_id(db: AsyncSession, company_id: int) -> Optional[Company]:
        result = await db.execute(select(Company).filter(Company.id == company_id))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_user_companies(db: AsyncSession, user_id: int) -> List[Company]:
        """Получить все компании пользователя"""
        result = await db.execute(
            select(Company).join(CompanyMember).filter(CompanyMember.user_id == user_id)
        )
        return result.scalars().all()
    
    @staticmethod
    async def create(db: AsyncSession, name: str, owner_id: int, niche: Optional[str] = None) -> Company:
        company = Company(
            name=name,
            owner_id=owner_id,
            niche=niche
        )
        db.add(company)
        await db.flush()
        await db.refresh(company)
        
        # Создаем запись членства с ролью OWNER
        membership = CompanyMember(
            user_id=owner_id,
            company_id=company.id,
            role=UserRole.OWNER
        )
        db.add(membership)
        
        await db.flush()
        await db.refresh(company)
        return company
    
    @staticmethod
    async def get_member_role(db: AsyncSession, user_id: int, company_id: int) -> Optional[UserRole]:
        """Получить роль пользователя в компании"""
        result = await db.execute(
            select(CompanyMember.role).filter(
                CompanyMember.user_id == user_id,
                CompanyMember.company_id == company_id
            )
        )
        member = result.scalar_one_or_none()
        return member
    
    @staticmethod
    async def add_member(db: AsyncSession, user_id: int, company_id: int, role: UserRole) -> CompanyMember:
        """Добавить участника в компанию"""
        membership = CompanyMember(
            user_id=user_id,
            company_id=company_id,
            role=role
        )
        db.add(membership)
        await db.flush()
        await db.refresh(membership)
        return membership
    
    @staticmethod
    async def update_member_role(db: AsyncSession, user_id: int, company_id: int, role: UserRole) -> Optional[CompanyMember]:
        """Обновить роль участника"""
        result = await db.execute(
            select(CompanyMember).filter(
                CompanyMember.user_id == user_id,
                CompanyMember.company_id == company_id
            )
        )
        member = result.scalar_one_or_none()
        if member:
            member.role = role
            await db.flush()
            await db.refresh(member)
        return member
    
    @staticmethod
    async def remove_member(db: AsyncSession, user_id: int, company_id: int) -> bool:
        """Удалить участника из компании"""
        result = await db.execute(
            select(CompanyMember).filter(
                CompanyMember.user_id == user_id,
                CompanyMember.company_id == company_id
            )
        )
        member = result.scalar_one_or_none()
        if member:
            await db.delete(member)
            await db.flush()
            return True
        return False
    
    @staticmethod
    async def get_company_members(db: AsyncSession, company_id: int) -> List[dict]:
        """Получить всех участников компании с информацией о пользователях"""
        result = await db.execute(
            select(CompanyMember, User).join(User).filter(CompanyMember.company_id == company_id)
        )
        members = []
        for member, user in result.all():
            members.append({
                "user_id": user.id,
                "user_email": user.email,
                "user_full_name": user.full_name,
                "role": member.role
            })
        return members
