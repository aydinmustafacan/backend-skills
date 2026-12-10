from core import Repository
from users.models import User


class UserRepository(Repository[User]):
    collection = "users"

    def find_by_email(self, email: str) -> User | None:
        return next(iter(self.find_all(email=email)), None)
