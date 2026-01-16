import jwt
import uuid
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from config.enums import BusinessType, RedisInitKeyConfig
from config.env import AppConfig, JwtConfig
from config.get_db import get_db
from exceptions.exception import LoginException  # 👈 导入 LoginException
from module_admin.annotation.log_annotation import Log
from module_admin.entity.vo.common_vo import CrudResponseModel
from module_admin.entity.vo.login_vo import UserLogin, UserRegister, Token
from module_admin.entity.vo.user_vo import CurrentUserModel, EditUserModel
from module_admin.service.login_service import CustomOAuth2PasswordRequestForm, LoginService, oauth2_scheme
from module_admin.service.user_service import UserService
from utils.log_util import logger
from utils.response_util import ResponseUtil

loginController = APIRouter()


# 用户登录
@loginController.post('/login', response_model=Token)
@Log(title='用户登录', business_type=BusinessType.OTHER, log_type='login')
async def login(
    request: Request,
    form_data: CustomOAuth2PasswordRequestForm = Depends(),
    query_db: AsyncSession = Depends(get_db)
):
    # 获取是否启用验证码
    captcha_enabled = await request.app.state.redis.get(
        f'{RedisInitKeyConfig.SYS_CONFIG.key}:sys.account.captchaEnabled'
    ) == 'true'

    user = UserLogin(
        userName=form_data.username,
        password=form_data.password,
        code=form_data.code,
        uuid=form_data.uuid,
        captchaEnabled=captcha_enabled,
    )

    # 👇 这一行会抛出 LoginException，不要包 try...except！
    authenticated_user = await LoginService.authenticate_user(request, query_db, user)

    # dept_name 暂不查询，设为 None
    dept_name = None

    access_token_expires = timedelta(minutes=JwtConfig.jwt_expire_minutes)
    session_id = str(uuid.uuid4())

    access_token = await LoginService.create_access_token(
        data={
            'user_id': str(authenticated_user.user_id),
            'user_name': authenticated_user.user_name,
            'dept_name': dept_name,
            'session_id': session_id,
        },
        expires_delta=access_token_expires,
    )

    # 存储 Token 到 Redis
    if AppConfig.app_same_time_login:
        await request.app.state.redis.set(
            f'{RedisInitKeyConfig.ACCESS_TOKEN.key}:{session_id}',
            access_token,
            ex=timedelta(minutes=JwtConfig.jwt_redis_expire_minutes),
        )
    else:
        await request.app.state.redis.set(
            f'{RedisInitKeyConfig.ACCESS_TOKEN.key}:{authenticated_user.user_id}',
            access_token,
            ex=timedelta(minutes=JwtConfig.jwt_redis_expire_minutes),
        )

    # 更新最后登录时间
    await UserService.edit_user_services(
        query_db,
        EditUserModel(userId=authenticated_user.user_id, loginDate=datetime.now(), type='status')
    )

    logger.info('登录成功')

    # 兼容 Swagger / ReDoc
    referer = request.headers.get('referer', '')
    if referer.endswith('docs') or referer.endswith('redoc'):
        return {'access_token': access_token, 'token_type': 'Bearer'}

    return ResponseUtil.success(msg='登录成功', dict_content={'token': access_token})


# 获取当前登录用户信息
@loginController.get('/getInfo', response_model=CurrentUserModel)
async def get_login_user_info(
    request: Request,
    current_user: CurrentUserModel = Depends(LoginService.get_current_user)
):
    logger.info('获取用户信息成功')
    return ResponseUtil.success(model_content=current_user)


# 获取当前登录用户的路由信息
@loginController.get('/getRouters')
async def get_login_user_routers(
    request: Request,
    current_user: CurrentUserModel = Depends(LoginService.get_current_user),
    query_db: AsyncSession = Depends(get_db),
):
    logger.info('获取用户路由成功')
    user_routers = await LoginService.get_current_user_routers(current_user.user.user_id, query_db)
    return ResponseUtil.success(data=user_routers)


# 用户注册
@loginController.post('/register', response_model=CrudResponseModel)
async def register_user(
    request: Request,
    user_register: UserRegister,
    query_db: AsyncSession = Depends(get_db)
):
    try:
        user_register_result = await LoginService.register_user_services(request, query_db, user_register)
        logger.info(user_register_result.message)
        return ResponseUtil.success(data=user_register_result, msg=user_register_result.message)
    except Exception as e:
        logger.error(f"注册失败: {str(e)}")
        return ResponseUtil.failure(msg="注册失败，请稍后重试")


# 用户退出登录
@loginController.post('/logout')
async def logout(
    request: Request,
    token: str = Depends(oauth2_scheme)
):
    try:
        payload = jwt.decode(
            token,
            JwtConfig.jwt_secret_key,
            algorithms=[JwtConfig.jwt_algorithm],
            options={'verify_exp': False}
        )
        token_id = payload.get('session_id') if AppConfig.app_same_time_login else payload.get('user_id')
        await LoginService.logout_services(request, token_id)
        logger.info('退出成功')
        return ResponseUtil.success(msg='退出成功')
    except Exception as e:
        logger.error(f"退出失败: {str(e)}")
        return ResponseUtil.failure(msg="退出失败，请稍后重试")