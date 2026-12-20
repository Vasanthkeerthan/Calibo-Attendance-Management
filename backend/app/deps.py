import hmac
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Batch, LearnerBatch, User
from app.schemas import UserProfile
from app.security import decode_access_token, session_stamp

bearer_scheme = HTTPBearer(auto_error=False)


def build_user_profile(db: Session, user: User) -> UserProfile:
    """Build unified user profile across admin, trainer, and learner roles."""
    full_name = "Calibo Administrator"
    mobile = None
    code = "ADM-001"
    trainer_id = None
    learner_id = None
    active_batch_id = None
    active_batch_name = None
    course_name = None

    if user.role == "trainer" and user.trainer_profile:
        full_name = user.trainer_profile.full_name
        mobile = user.trainer_profile.mobile
        code = user.trainer_profile.trainer_code
        trainer_id = user.trainer_profile.id
    elif user.role == "learner" and user.learner_profile:
        full_name = user.learner_profile.full_name
        mobile = user.learner_profile.mobile
        code = user.learner_profile.learner_code
        learner_id = user.learner_profile.id
        active_lb = (
            db.query(LearnerBatch)
            .filter(LearnerBatch.learner_id == learner_id, LearnerBatch.is_active.is_(True))
            .first()
        )
        if active_lb:
            batch = db.query(Batch).filter(Batch.id == active_lb.batch_id).first()
            if batch:
                active_batch_id = batch.id
                active_batch_name = batch.batch_name
                course_name = batch.course_name

    return UserProfile(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        full_name=full_name,
        mobile=mobile,
        code=code,
        trainer_id=trainer_id,
        learner_id=learner_id,
        active_batch_id=active_batch_id,
        active_batch_name=active_batch_name,
        course_name=course_name,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and validate the current authenticated user from JWT."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
        )
    payload = decode_access_token(credentials.credentials)
    if not payload or type(payload.get("user_id")) is not int or not 0 < payload["user_id"] < 2**63:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )

    user = db.query(User).filter(User.id == int(payload["user_id"])).first()
    stamp = payload.get("stamp")
    if (not user or not user.is_active or user.role not in ("admin", "trainer", "learner")
            or user.role != payload.get("role") or not isinstance(stamp, str)
            or not hmac.compare_digest(stamp.encode(), session_stamp(user.password_hash).encode())):
        raise HTTPException(401, "Invalid or expired authentication token")
    if ((user.role == "trainer" and (not user.trainer_profile or user.trainer_profile.status != "Active"))
            or (user.role == "learner" and (not user.learner_profile or user.learner_profile.status != "Active"))):
        raise HTTPException(403, "Access denied")
    return user


def require_roles(*roles: str):
    """Dependency factory enforcing RBAC role membership."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user

    return _checker
