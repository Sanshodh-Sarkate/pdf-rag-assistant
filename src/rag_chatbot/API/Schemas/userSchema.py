from narwhals.selectors import string
from sqlalchemy.orm import Mapped, mapped_column
from langchain_postgres.vectorstores import Base
class Userschema(Base):
    """Registered user account for Server / Developer Mode."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(string(36) , primary_key=True ,  default=new_id)