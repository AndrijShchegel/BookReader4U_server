from fastapi import Header, HTTPException
from firebase_admin.auth import verify_id_token

def get_user_id(authorization: str = Header(...)) -> str:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    token = authorization.removeprefix("Bearer ")
    try:
        return verify_id_token(token)["uid"]
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")