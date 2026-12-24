from pydantic import BaseModel

class OrgCreate(BaseModel):
    brand_name: str
    email: str

class OrgResponse(BaseModel):
    id: int
    brand_name: str
    email: str
    class Config:
        from_attributes = True
