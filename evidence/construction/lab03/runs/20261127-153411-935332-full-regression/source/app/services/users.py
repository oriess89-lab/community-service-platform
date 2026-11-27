from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash

from app.domain.booking import RuleViolation
from app.domain.users import normalize_profile, registration_values
from app.repositories.data import UserRepository
from app.services.booking import lock_users, require_user


class UserService:
    def __init__(self, sessions):
        self.sessions = sessions

    def register(self, username, password, email, phone):
        values = registration_values(username, password, email, phone)
        try:
            with self.sessions.begin() as session:
                return UserRepository(session).add(**values).id
        except IntegrityError:
            raise RuleViolation("DUPLICATE_USER_DATA") from None

    def authenticate(self, username, password):
        if not isinstance(username, str) or not isinstance(password, str):
            return None

    def create_admin(self, username, password, email, phone):
        """仅供受信任本机CLI；公开注册始终不接收role。"""
        values = registration_values(username, password, email, phone)
        try:
            with self.sessions.begin() as session:
                return UserRepository(session).add(**values, role="admin").id
        except IntegrityError:
            raise RuleViolation("DUPLICATE_USER_DATA") from None
        with self.sessions.begin() as session:
            user = UserRepository(session).by_username(username)
            if user and user.active and check_password_hash(user.password_hash, password):
                return user.id
            return None

    def update_profile(self, actor_id, target_id, email, phone):
        values = normalize_profile(email, phone)
        try:
            with self.sessions.begin() as session:
                require_user(session, actor_id)
                lock_users(session, [actor_id, target_id])
                actor = require_user(session, actor_id)
                if actor.id != target_id and actor.role != "admin":
                    raise RuleViolation("FORBIDDEN")
                target = require_user(session, target_id)
                UserRepository(session).update_profile(target, *values)
        except IntegrityError:
            raise RuleViolation("DUPLICATE_USER_DATA") from None

    def deactivate(self, actor_id, target_id):
        with self.sessions.begin() as session:
            require_user(session, actor_id)
            lock_users(session, [actor_id, target_id])
            actor = require_user(session, actor_id)
            if actor.role != "admin":
                raise RuleViolation("FORBIDDEN")
            target = require_user(session, target_id)
            UserRepository(session).deactivate(target)
