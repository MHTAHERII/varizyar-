from fastapi import APIRouter

from app.api.v1 import auth, cards, deposits, device_tokens, payments, simulator, sms, stores

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(cards.router)
api_router.include_router(stores.router)
api_router.include_router(device_tokens.router)
api_router.include_router(payments.router)
api_router.include_router(sms.router)
api_router.include_router(deposits.router)
api_router.include_router(simulator.router)
