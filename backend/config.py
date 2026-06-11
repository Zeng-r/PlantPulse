import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data", "memory")
PLANT_DB_DIR = os.path.join(BASE_DIR, "data", "plant_db")
NAME_CACHE_DIR = os.path.join(BASE_DIR, "data", "name_cache")
KNOWLEDGE_DIR = os.path.join(BASE_DIR, "data", "knowledge_base")

SCHEMA_VERSION = 2

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(PLANT_DB_DIR, exist_ok=True)
os.makedirs(NAME_CACHE_DIR, exist_ok=True)
os.makedirs(KNOWLEDGE_DIR, exist_ok=True)
