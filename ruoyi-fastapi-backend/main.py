# ruoyi-fastapi-backend/main.py
from fastapi import FastAPI
from module_admin.controller.device_controller import deviceController

app = FastAPI(
    title="RuoYi-FastAPI",
    description="设备管理接口",
    version="1.0.0"
)

# ✅ 关键修改：加上 /api 前缀，匹配前端代理
app.include_router(deviceController, prefix="/api/device")

@app.get("/")
def read_root():
    return {"message": "Welcome to RuoYi-FastAPI!"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=True)