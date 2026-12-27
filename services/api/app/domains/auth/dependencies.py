"""El candado de las rutas protegidas: `get_current_user`.

Una ruta se protege pidiendo el usuario actual:

    def mi_ruta(caller: CurrentUser): ...

FastAPI ejecuta `get_current_user` antes que la ruta. Si no hay token, o no
vale, responde 401 y la ruta ni se ejecuta. Si vale, la ruta recibe el
`User` de la base de datos, con su rol de ahora, no el de cuando hizo login.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from ...config import Settings
from ...dependencies import get_settings
from ...schemas import ErrorResponse
from ..users import service as users_service
from ..users.database import UserRepository
from ..users.dependencies import get_user_repository
from ..users.exceptions import NotAllowedError, UserNotFoundError
from ..users.schemas import User
from .exceptions import InvalidTokenError
from .security import decode_access_token_claims

# Lee `Authorization: Bearer <token>`. `tokenUrl` le dice a `/docs` dónde
# hacer login con el botón *Authorize*. `auto_error=False`: sin cabecera
# devuelve None y el 401 lo damos nosotros, con un mensaje en español.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

# El 401 en la documentación de `/docs`, para las rutas protegidas.
UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Sin token, o token no válido o caducado"}}

# Y el 403, para las que además usan `require_admin`.
FORBIDDEN = {403: {"model": ErrorResponse, "description": "La cuenta no es de un administrador"}}


def unauthorized(detail: str) -> HTTPException:
    # `WWW-Authenticate: Bearer` es lo que exige el estándar en un 401:
    # le dice al cliente con qué esquema autenticarse.
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    users: Annotated[UserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    """El usuario dueño del token. 401 ante cualquier fallo, sin decir cuál."""
    if not token:
        raise unauthorized("Falta el token. Inicia sesión en POST /auth/login.")
    try:
        claims = decode_access_token_claims(token, settings.require_jwt_secret())
        # Un token bien firmado de una cuenta ya borrada tampoco vale.
        user = users_service.get_user(users, claims.user_id)
    except (InvalidTokenError, UserNotFoundError):
        raise unauthorized("Token no válido o caducado.") from None
    if not user.is_active or _issued_before_password_change(claims.issued_at, user):
        raise unauthorized("Token no válido o caducado.")
    return user


def _issued_before_password_change(issued_at: int, user: User) -> bool:
    """Si el token es de antes del último cambio de contraseña (AUTH-03).

    `iat` va en segundos enteros y la fecha del cambio lleva microsegundos.
    Se compara con el segundo del cambio redondeado hacia abajo: el token
    que se emite justo después, en el mismo segundo, tiene que valer.
    """
    if user.password_changed_at is None:
        return False
    return issued_at < int(user.password_changed_at.timestamp())


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(caller: CurrentUser) -> None:
    """Para una ruta entera que solo es de administradores: `dependencies=[Depends(require_admin)]`."""
    try:
        users_service.ensure_admin(caller)
    except NotAllowedError as error:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(error)) from error
