# ruoyi-fastapi-backend/main.py
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

# 👇 替换成你的 MySQL 连接信息（根据 Navicat 里的配置）
DATABASE_URL = "mysql+pymysql://root:123456@localhost:3306/ruoyi_fastapi?charset=utf8mb4"

# 创建异步引擎
engine = create_async_engine(DATABASE_URL, poolclass=NullPool)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# 导入控制器
from module_admin.controller.device_controller import deviceController

app = FastAPI(
    title="RuoYi-FastAPI",
    description="设备管理接口",
    version="1.0.0"
)

# 路由
app.include_router(deviceController, prefix="/api/device")

# ✅ 关键：启动时加载模型并确保表结构同步（开发环境用）
@app.on_event("startup")
async def startup():
    # 必须导入 SysDevice 才能让 Base 知道这个表
    from module_admin.entity.do.device_do import SysDevice, Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

@app.get("/")
def read_root():
    return {"message": "Welcome to RuoYi-FastAPI!"}

# ✅ 提供一个依赖项（如果 controller 需要 db session）
async def get_db():
    async with async_session() as session:
        yield session

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=True)