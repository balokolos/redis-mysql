#############################################
## example python code to use redis for a rest api backend query a database for user profile data
#############################################

from fastapi import FastAPI, HTTPException
import redis
import json
from sqlalchemy import create_engine, text

app = FastAPI()

# -----------------------------
# Redis Configuration
# -----------------------------
redis_client = redis.Redis(
    host="localhost",
    port=6379,
    db=0,
    decode_responses=True  # return string instead of bytes
)

CACHE_TTL = 60  # seconds

# -----------------------------
# Database Configuration
# -----------------------------
DB_URL = "mysql+pymysql://user:password@localhost:3306/mydb"
engine = create_engine(DB_URL, pool_size=10, max_overflow=20)

# -----------------------------
# Helper: Get user from DB
# -----------------------------
def get_user_from_db(user_id: int):
    query = text("SELECT id, name, email FROM users WHERE id = :id")
    with engine.connect() as conn:
        result = conn.execute(query, {"id": user_id}).fetchone()
        
        if not result:
            return None

        return {
            "id": result.id,
            "name": result.name,
            "email": result.email
        }

# -----------------------------
# API Endpoint
# -----------------------------
@app.get("/users/{user_id}")
def get_user(user_id: int):
    cache_key = f"user:{user_id}"

    # 1. Try Redis cache
    cached_data = redis_client.get(cache_key)
    if cached_data:
        print("Cache HIT")
        return json.loads(cached_data)

    # 2. Cache miss → query DB
    print("Cache MISS")
    user = get_user_from_db(user_id)

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # 3. Store in Redis
    redis_client.setex(
        cache_key,
        CACHE_TTL,
        json.dumps(user)
    )

    return user

# -----------------------------
# Update API (Cache Invalidation)
# -----------------------------
@app.put("/users/{user_id}")
def update_user(user_id: int, name: str):
    update_query = text("UPDATE users SET name = :name WHERE id = :id")

    with engine.connect() as conn:
        conn.execute(update_query, {"id": user_id, "name": name})
        conn.commit()

    # Invalidate cache
    cache_key = f"user:{user_id}"
    redis_client.delete(cache_key)

    return {"message": "User updated"}
