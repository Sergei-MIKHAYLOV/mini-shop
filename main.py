from config.config import load_config
import logging
from fastapi import FastAPI
from api.order_service import router as order_service

app = FastAPI()
app.include_router(order_service)

config = load_config()
logging.basicConfig(level=config.log.level, format=config.log.format)
logger = logging.getLogger(__name__)
