import logging
from datetime import datetime, timedelta, timezone
from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import BaseModel, Field


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("learning_resources")

app = FastAPI(title="Learning Resource API")

SECRET_KEY = "training-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Credentialed CORS requests require an explicit origin allow-list.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

USERS = {
    "admin01": {
        "username": "admin01",
        "password": "123456",
        "role": "admin",
        "is_active": True,
    },
    "student01": {
        "username": "student01",
        "password": "123456",
        "role": "user",
        "is_active": True,
    },
    "student02": {
        "username": "student02",
        "password": "123456",
        "role": "user",
        "is_active": False,
    },
}

RESOURCES = {
    1: {
        "id": 1,
        "title": "JWT Authorization",
        "description": "Tài liệu hướng dẫn giải mã JWT",
        "url": "https://example.com/jwt.pdf",
        "is_published": True,
        "created_by": "admin01",
    },
    2: {
        "id": 2,
        "title": "Admin Draft",
        "description": "Tài liệu nội bộ chưa công khai",
        "url": "https://example.com/admin-draft.pdf",
        "is_published": False,
        "created_by": "admin01",
    },
}


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    username: str
    role: Literal["admin", "user"]
    is_active: bool


class ResourceCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2_000)
    url: str = Field(min_length=1, max_length=2_000)


class PublishRequest(BaseModel):
    is_published: bool = True


class ResourceResponse(BaseModel):
    id: int
    title: str
    description: str
    url: str
    is_published: bool
    created_by: str


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Add observability only; authentication is handled by dependencies."""
    request_id = str(uuid4())
    started_at = perf_counter()

    response = await call_next(request)
    process_time = perf_counter() - started_at

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = f"{process_time:.6f}"
    logger.info(
        "request_id=%s method=%s path=%s status_code=%s process_time=%.6fs",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        process_time,
    )
    return response


def credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def create_access_token(username: str, role: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return jwt.encode(
        {"sub": username, "role": role, "exp": expires_at},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """Verify the JWT, then obtain the authoritative user record from the system."""
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require_exp": True},
        )
        username = payload.get("sub")
        token_role = payload.get("role")
        if (
            not isinstance(username, str)
            or not username
            or not isinstance(token_role, str)
            or not token_role
        ):
            raise credentials_exception()
    except JWTError:
        raise credentials_exception()

    user = USERS.get(username)
    if user is None:
        raise credentials_exception()

    # This state is read on every request, so a newly locked account is blocked.
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )

    # Do not use token_role for authorization. The database/system record is authoritative.
    return user


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permission required",
        )
    return current_user


def get_resource_or_404(resource_id: int) -> dict:
    resource = RESOURCES.get(resource_id)
    if resource is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found")
    return resource


@app.post("/auth/login", response_model=TokenResponse)
def login(credentials: LoginRequest):
    user = USERS.get(credentials.username)
    if user is None or user["password"] != credentials.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )

    return TokenResponse(
        access_token=create_access_token(user["username"], user["role"])
    )


@app.get("/users/me", response_model=UserResponse)
def read_current_user(current_user: dict = Depends(get_current_user)):
    return current_user


@app.get("/resources", response_model=list[ResourceResponse])
def list_resources(current_user: dict = Depends(get_current_user)):
    resources = list(RESOURCES.values())
    if current_user["role"] == "user":
        resources = [resource for resource in resources if resource["is_published"]]
    return resources


@app.get("/resources/{resource_id}", response_model=ResourceResponse)
def read_resource(resource_id: int, current_user: dict = Depends(get_current_user)):
    resource = get_resource_or_404(resource_id)
    if current_user["role"] == "user" and not resource["is_published"]:
        # Hide internal drafts from ordinary users.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found")
    return resource


@app.post(
    "/resources",
    response_model=ResourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_resource(
    resource_data: ResourceCreate,
    current_user: dict = Depends(require_admin),
):
    resource_id = max(RESOURCES, default=0) + 1
    resource = {
        "id": resource_id,
        **resource_data.model_dump(),
        "is_published": False,
        "created_by": current_user["username"],
    }
    RESOURCES[resource_id] = resource
    return resource


@app.patch("/resources/{resource_id}/publish", response_model=ResourceResponse)
def set_resource_publish_status(
    resource_id: int,
    publish_data: PublishRequest,
    current_user: dict = Depends(require_admin),
):
    resource = get_resource_or_404(resource_id)
    resource["is_published"] = publish_data.is_published
    return resource


@app.delete("/resources/{resource_id}")
def delete_resource(
    resource_id: int,
    current_user: dict = Depends(require_admin),
):
    get_resource_or_404(resource_id)
    del RESOURCES[resource_id]
    return {
        "message": f"Resource {resource_id} has been deleted",
        "deleted_by": current_user["username"],
    }


@app.get("/health")
def health_check():
    return {"status": "UP"}
