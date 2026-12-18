from app.core.errors import DuplicateError, NotFoundError, UnauthorizedError
from app.security.passwords import PasswordHasher
from app.security.principal import ADMIN_ROLE
from app.security.users.model import User, normalise_email
from app.security.users.repository import UserRepository

INVALID_CREDENTIALS = "invalid email or password"


class UserService:
    def __init__(self, repository: UserRepository, passwords: PasswordHasher) -> None:
        self._repository = repository
        self._passwords = passwords
        # Verified when the email is unknown, so that a missing account takes as long as a wrong password.
        self._dummy_hash = passwords.hash("not-a-real-password")

    async def register(self, email: str, password: str) -> User:
        user = User(email=normalise_email(email), password_hash=self._passwords.hash(password))
        try:
            return await self._repository.insert(user)
        except DuplicateError:
            raise DuplicateError("a user with this email already exists") from None

    async def verify_credentials(self, email: str, password: str) -> User:
        user = await self._repository.find_by_email(normalise_email(email))
        if user is None:
            self._passwords.verify(self._dummy_hash, password)
            raise UnauthorizedError(INVALID_CREDENTIALS)
        if not self._passwords.verify(user.password_hash, password):
            raise UnauthorizedError(INVALID_CREDENTIALS)
        return user

    async def get(self, user_id: str) -> User:
        user = await self._repository.find(user_id)
        if user is None:
            raise NotFoundError("user")
        return user

    async def ensure_admin(self, email: str, password: str) -> User:
        """Create the admin account, or give an existing account the admin role (password unchanged)."""
        user = await self._repository.find_by_email(normalise_email(email))
        if user is None:
            user = await self.register(email, password)
        if ADMIN_ROLE not in user.roles:
            user.roles = user.roles | {ADMIN_ROLE}
            user = await self._repository.update(user)
        return user
