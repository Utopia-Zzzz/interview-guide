"""FastAPI application entry point for the AI Interview Platform."""

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
# Suppress noisy library loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("aiosqlite").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Startup and shutdown lifecycle."""
    await settings.initialize()
    try:
        # 以 debugpy 为例
        import debugpy
        # 监听所有网络接口的 5678 端口，等待 IDE 连接
        debugpy.listen(("0.0.0.0", 5678))
        print("⏳ Waiting for debugger attach...")
        debugpy.wait_for_client()  # 程序会在此暂停，直到 IDE 连接上来
        debugpy.breakpoint()       # 可选的，让程序在连接后自动进入断点
        from app.modules.llm_provider.service import register_all_on_startup
        await register_all_on_startup()
    except Exception as e:
        # 启动注册失败不阻塞应用启动；后续接口会抛 No chat client registered 便于排查
        logging.getLogger(__name__).error(
            f"Failed to register LLM providers on startup: {e}"
        )
    yield
    await settings.close()


app = FastAPI(
    title="AI Interview Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _register_middlewares():
    """Register rate limit middleware after app is created."""
    try:
        from app.common.rate_limit import RateLimitMiddleware
        app.add_middleware(RateLimitMiddleware)
    except ImportError:
        pass


def _register_exception_handlers():
    """Register global exception handlers."""
    try:
        from app.common.exception_handlers import register_exception_handlers
        register_exception_handlers(app)
    except ImportError:
        pass


def _register_routers():
    """Import and register all module routers."""
    logger = logging.getLogger(__name__)

    _ROUTERS = [
        ("llm_provider", "app.modules.llm_provider.router"),
        ("resume", "app.modules.resume.router"),
        ("interview", "app.modules.interview.router"),
        ("schedule", "app.modules.schedule.router"),
        ("knowledgebase", "app.modules.knowledgebase.router"),
        ("voice_interview", "app.modules.voice_interview.router"),
        ("rag_chat", "app.modules.rag_chat.router"),
        ("skill", "app.modules.skill.router"),
    ]

    for name, module_path in _ROUTERS:
        try:
            mod = __import__(module_path, fromlist=["router"])
            app.include_router(mod.router)
            logger.info("Router registered: %s", name)
        except Exception:
            logger.exception("Failed to register router: %s", name)


# Initialize components that depend on the app object
_register_exception_handlers()
_register_middlewares()
_register_routers()
