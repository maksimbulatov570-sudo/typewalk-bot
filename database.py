import aiosqlite

DB_PATH = "typewalk.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS finds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                photo_id TEXT,
                latitude REAL,
                longitude REAL,
                city TEXT,
                find_type TEXT,
                caption TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS saved (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                find_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, find_id)
            )
        """)
        await db.commit()


async def save_find(user_id, username, photo_id, latitude, longitude, city, find_type, caption=None):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO finds (user_id, username, photo_id, latitude, longitude, city, find_type, caption) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, username, photo_id, latitude, longitude, city, find_type, caption),
        )
        await db.commit()
        return cursor.lastrowid


async def get_random_find():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT * FROM finds ORDER BY RANDOM() LIMIT 1")
        return await cursor.fetchone()


async def get_total_count():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM finds")
        row = await cursor.fetchone()
        return row[0]


async def get_cities():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT city, COUNT(*) as cnt FROM finds GROUP BY city ORDER BY cnt DESC")
        return await cursor.fetchall()


async def get_user_count():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT COUNT(DISTINCT user_id) FROM finds")
        row = await cursor.fetchone()
        return row[0]


async def save_to_collection(user_id, find_id):
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            await db.execute(
                "INSERT INTO saved (user_id, find_id) VALUES (?, ?)",
                (user_id, find_id),
            )
            await db.commit()
            return True
        except Exception:
            return False


async def get_saved_finds(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT f.* FROM finds f JOIN saved s ON f.id = s.find_id WHERE s.user_id = ? ORDER BY s.created_at DESC",
            (user_id,),
        )
        return await cursor.fetchall()


async def get_saved_count(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT COUNT(*) FROM saved WHERE user_id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()
        return row[0]
