from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.schemas import UserCreate, UserResponse, Token, CompanyCreate, CompanyResponse, CompanyMemberCreate, CompanyWithMembersResponse, MemberInfo
from app.models import User, Company, CompanyMember
from app.services import UserService, CompanyService, verify_password, create_access_token
from app.api.deps import get_current_user, get_company_member
from app.core.enums import UserRole
from datetime import timedelta
from app.core.config import settings

router = APIRouter(prefix="/auth", tags=["Auth & Companies"])


@router.post("/register", response_model=UserResponse)
async def register(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Регистрация нового пользователя"""
    # Проверяем, существует ли пользователь
    existing_user = await UserService.get_by_email(db, user_data.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким email уже существует"
        )
    
    # Создаем пользователя
    user = await UserService.create(
        db=db,
        email=user_data.email,
        password=user_data.password,
        full_name=user_data.full_name
    )
    return user


@router.post("/login", response_model=Token)
async def login(form_data: dict, db: AsyncSession = Depends(get_db)):
    """Аутентификация пользователя"""
    from urllib.parse import parse_qs
    
    # Парсим form data
    username = form_data.get("username")
    password = form_data.get("password")
    
    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Необходимо указать username и password"
        )
    
    # Находим пользователя
    user = await UserService.get_by_email(db, username)
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Пользователь не активен"
        )
    
    # Создаем токен
    access_token = create_access_token(
        data={"sub": str(user.id), "email": user.email},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Получить информацию о текущем пользователе"""
    return current_user


@router.post("/companies", response_model=CompanyResponse)
async def create_company(
    company_data: CompanyCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Создать новую компанию (создатель становится OWNER)"""
    company = await CompanyService.create(
        db=db,
        name=company_data.name,
        owner_id=current_user.id,
        niche=company_data.niche
    )
    return company


@router.get("/companies", response_model=list[CompanyResponse])
async def list_companies(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Получить список всех компаний пользователя"""
    companies = await CompanyService.get_user_companies(db, current_user.id)
    return companies


@router.get("/companies/{company_id}", response_model=CompanyWithMembersResponse)
async def get_company(
    company_id: int,
    member: CompanyMember = Depends(get_company_member),
    db: AsyncSession = Depends(get_db)
):
    """Получить информацию о компании и её участниках"""
    company = await CompanyService.get_by_id(db, company_id)
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Компания не найдена"
        )
    
    members = await CompanyService.get_company_members(db, company_id)
    
    return {
        "id": company.id,
        "name": company.name,
        "niche": company.niche,
        "owner_id": company.owner_id,
        "created_at": company.created_at,
        "members": members
    }


@router.post("/companies/{company_id}/members", response_model=MemberInfo)
async def add_member_to_company(
    company_id: int,
    member_data: CompanyMemberCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Добавить участника в компанию (только OWNER или ADMIN)"""
    # Проверяем роль текущего пользователя
    current_role = await CompanyService.get_member_role(db, current_user.id, company_id)
    if current_role not in [UserRole.OWNER, UserRole.ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Только OWNER или ADMIN могут добавлять участников"
        )
    
    # Проверяем, существует ли пользователь
    user_to_add = await UserService.get_by_id(db, member_data.user_id)
    if not user_to_add:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден"
        )
    
    # Проверяем, не является ли он уже участником
    existing_role = await CompanyService.get_member_role(db, member_data.user_id, company_id)
    if existing_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь уже является участником компании"
        )
    
    # Добавляем участника
    membership = await CompanyService.add_member(
        db=db,
        user_id=member_data.user_id,
        company_id=company_id,
        role=member_data.role
    )
    
    return {
        "user_id": user_to_add.id,
        "user_email": user_to_add.email,
        "user_full_name": user_to_add.full_name,
        "role": membership.role
    }


@router.patch("/companies/{company_id}/members/{user_id}/role")
async def update_member_role(
    company_id: int,
    user_id: int,
    new_role: UserRole,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Обновить роль участника (только OWNER)"""
    # Проверяем роль текущего пользователя
    current_role = await CompanyService.get_member_role(db, current_user.id, company_id)
    if current_role != UserRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Только OWNER может изменять роли"
        )
    
    # Нельзя понизить роль OWNER
    existing_role = await CompanyService.get_member_role(db, user_id, company_id)
    if existing_role == UserRole.OWNER and user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нельзя изменить роль другого OWNER"
        )
    
    updated_member = await CompanyService.update_member_role(db, user_id, company_id, new_role)
    if not updated_member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Участник не найден"
        )
    
    return {"message": "Роль успешно обновлена", "new_role": new_role.value}


@router.delete("/companies/{company_id}/members/{user_id}")
async def remove_member_from_company(
    company_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Удалить участника из компании (только OWNER или ADMIN)"""
    # Проверяем роль текущего пользователя
    current_role = await CompanyService.get_member_role(db, current_user.id, company_id)
    if current_role not in [UserRole.OWNER, UserRole.ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Только OWNER или ADMIN могут удалять участников"
        )
    
    # OWNER не может быть удален (только сам себя, но это странно)
    existing_role = await CompanyService.get_member_role(db, user_id, company_id)
    if existing_role == UserRole.OWNER and user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нельзя удалить OWNER из компании"
        )
    
    removed = await CompanyService.remove_member(db, user_id, company_id)
    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Участник не найден"
        )
    
    return {"message": "Участник успешно удален"}
