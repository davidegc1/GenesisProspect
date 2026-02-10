from pydantic import BaseModel


class ICPProfile(BaseModel):
    """Represents one row from the ICP table."""
    categoria: str
    industria: str
    sub_industria: str
    keywords: list[str]
