# service/device_service.py
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
import pandas as pd
import io
import secrets  # ← 新增导入

from ..dao.device_dao import DeviceDao
from ..dao.user_dao import UserDao
from ..entity.vo.device_vo import (
    DeviceCreateVO,
    DeviceUpdateVO,
    DeviceCreateRequestVO,
    DeviceQueryVO,
    DeviceListVO,
    DeviceResponseVO,
    DeviceDeleteVO,
    DeviceImportResultVO,
    DevicePersonaConfigVO,  # ← 新增导入
    DevicePersonaConfigResponseVO  # ← 新增导入
)
from utils.log_util import logger


class DeviceService:
    """设备管理服务"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_device_list(self, query: DeviceQueryVO, include_deleted: bool = False) -> DeviceListVO:
        """获取设备列表（分页）"""
        try:
            offset = (query.page_num - 1) * query.page_size

            if include_deleted:
                devices, total = await DeviceDao.get_all_device_list(
                    db=self.db,
                    device_name=query.device_name,
                    sn=query.sn,
                    model=query.model,
                    status=query.status,
                    online_status=query.online_status,
                    user_id=query.user_id,
                    offset=offset,
                    limit=query.page_size
                )
            else:
                devices, total = await DeviceDao.get_device_list(
                    db=self.db,
                    device_name=query.device_name,
                    sn=query.sn,
                    model=query.model,
                    status=query.status,
                    online_status=query.online_status,
                    user_id=query.user_id,
                    offset=offset,
                    limit=query.page_size
                )

            total_pages = (total + query.page_size - 1) // query.page_size if query.page_size > 0 else 0

            items = []
            for device in devices:
                device_vo = DeviceResponseVO.from_orm(device)
                items.append(device_vo)

            return DeviceListVO(
                total=total,
                page_num=query.page_num,
                page_size=query.page_size,
                total_pages=total_pages,
                items=items
            )

        except Exception as e:
            logger.error(f"获取设备列表失败: {str(e)}")
            raise

    async def create_device(self, device_data: DeviceCreateRequestVO, operator_id: int) -> DeviceResponseVO:
        """创建设备"""
        try:
            existing_device = await DeviceDao.get_device_by_sn(self.db, device_data.sn)
            if existing_device:
                raise ValueError(f"序列号 {device_data.sn} 已存在")

            if device_data.device_id:
                exists = await DeviceDao.check_device_id_exists(self.db, device_data.device_id)
                if exists:
                    raise ValueError(f"设备ID {device_data.device_id} 已存在")

            device_dict = device_data.dict(exclude_unset=True)
            device_dict.update({
                'create_by': operator_id,
                'update_by': operator_id,
                'create_time': datetime.now(),
                'update_time': datetime.now(),
            })

            if device_data.user_id:
                device_dict['bind_time'] = datetime.now()

            device = await DeviceDao.create_device(self.db, device_dict)

            if device_data.user_id:
                bind_history_data = {
                    'device_id': device.device_id,
                    'user_id': device_data.user_id,
                    'bind_time': datetime.now(),
                    'operator_id': operator_id,
                }
                await DeviceDao.create_bind_history(self.db, bind_history_data)

            await self.db.commit()
            await self.db.refresh(device)

            return DeviceResponseVO.from_orm(device)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"创建设备失败: {str(e)}", exc_info=True)
            raise

    async def update_device(self, device_id: int, update_data: DeviceUpdateVO, operator_id: int) -> Optional[
        DeviceResponseVO]:
        """更新设备信息"""
        try:
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return None

            current_user_id = device.user_id
            new_user_id = update_data.user_id

            update_dict = update_data.model_dump(exclude_none=True)
            update_dict.update({
                'update_by': operator_id,
                'update_time': datetime.now()
            })

            if new_user_id != current_user_id:
                if current_user_id:
                    await self._unbind_user_internal(
                        device_id=device_id,
                        current_user_id=current_user_id,
                        operator_id=operator_id,
                        reason="更新设备时自动解绑"
                    )

                if new_user_id:
                    update_dict['bind_time'] = datetime.now()
                    bind_history_data = {
                        'device_id': device_id,
                        'user_id': new_user_id,
                        'bind_time': datetime.now(),
                        'operator_id': operator_id
                    }
                    await DeviceDao.create_bind_history(self.db, bind_history_data)

            success = await DeviceDao.update_device(self.db, device_id, update_dict)
            if not success:
                return None

            await self.db.commit()

            updated_device = await DeviceDao.get_device_by_id(self.db, device_id)
            if updated_device:
                logger.info(f"设备 {device_id} 更新成功，操作人: {operator_id}")
                return DeviceResponseVO.from_orm(updated_device)

            return None

        except Exception as e:
            await self.db.rollback()
            logger.error(f"更新设备失败: {str(e)}")
            raise

    async def delete_device(self, device_id: int, delete_data: DeviceDeleteVO, operator_id: int) -> bool:
        """删除设备"""
        try:
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return False

            success = await DeviceDao.soft_delete_device(
                db=self.db,
                device_id=device_id,
                delete_reason=delete_data.delete_reason,
                delete_by=operator_id
            )

            await self.db.commit()

            if success:
                logger.info(f"设备 {device_id} 已被软删除，操作人: {operator_id}")

            return success

        except Exception as e:
            await self.db.rollback()
            logger.error(f"删除设备失败: {str(e)}")
            raise

    async def unbind_device(self, device_id: int, reason: Optional[str] = None, operator_id: int = None) -> bool:
        """解绑设备"""
        try:
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return False

            if not device.user_id:
                return False

            current_user_id = device.user_id

            return await self._unbind_user_internal(
                device_id=device_id,
                current_user_id=current_user_id,
                operator_id=operator_id,
                reason=reason
            )

        except Exception as e:
            await self.db.rollback()
            logger.error(f"解绑设备失败: {str(e)}")
            raise

    async def _unbind_user_internal(self, device_id: int, current_user_id: int,
                                    operator_id: int, reason: Optional[str] = None) -> bool:
        """内部解绑逻辑"""
        try:
            update_data = {
                'user_id': None,
                'bind_time': None,
                'update_by': operator_id,
                'update_time': datetime.now()
            }

            success = await DeviceDao.update_device(self.db, device_id, update_data)
            if not success:
                return False

            unbind_success = await DeviceDao.update_bind_history(
                db=self.db,
                device_id=device_id,
                user_id=current_user_id,
                unbind_time=datetime.now(),
                reason=reason,
                operator_id=operator_id
            )

            if not unbind_success:
                logger.warning(f"设备 {device_id} 解绑成功，但更新绑定历史失败")

            await self.db.commit()

            logger.info(f"设备 {device_id} 解绑用户 {current_user_id}，操作人: {operator_id}")

            return True

        except Exception as e:
            await self.db.rollback()
            logger.error(f"内部解绑逻辑失败: {str(e)}")
            raise

    async def bind_user_to_device(self, device_id: int, user_id: int, operator_id: int) -> bool:
        """绑定用户到设备"""
        try:
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return False

            if device.user_id and device.user_id != user_id:
                await self._unbind_user_internal(
                    device_id=device_id,
                    current_user_id=device.user_id,
                    operator_id=operator_id,
                    reason="重新绑定前自动解绑"
                )

            update_data = {
                'user_id': user_id,
                'bind_time': datetime.now(),
                'update_by': operator_id,
                'update_time': datetime.now()
            }

            success = await DeviceDao.update_device(self.db, device_id, update_data)
            if not success:
                return False

            bind_history_data = {
                'device_id': device_id,
                'user_id': user_id,
                'bind_time': datetime.now(),
                'operator_id': operator_id
            }
            await DeviceDao.create_bind_history(self.db, bind_history_data)

            await self.db.commit()

            logger.info(f"用户 {user_id} 绑定到设备 {device_id}，操作人: {operator_id}")

            return True

        except Exception as e:
            await self.db.rollback()
            logger.error(f"绑定用户到设备失败: {str(e)}")
            raise

    # ========== 新增：生成设备 Token ==========
    async def generate_device_token(self, device_id: int) -> str:
        """为设备生成新的访问 Token（7天有效期）"""
        try:
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                raise ValueError("设备不存在")

            # 生成安全随机 Token
            new_token = secrets.token_urlsafe(32)
            # 使用 naive datetime（与数据库字段一致）
            token_expire = datetime.now() + timedelta(days=7)

            # 更新数据库
            update_data = {
                'token': new_token,
                'token_expire': token_expire,
                'update_time': datetime.now()
            }

            success = await DeviceDao.update_device(self.db, device_id, update_data)
            if not success:
                raise RuntimeError("更新 Token 失败")

            await self.db.commit()
            # 不需要 refresh，因为不返回 device 对象

            logger.info(f"为设备 {device_id} 生成新 Token")
            return new_token

        except Exception as e:
            await self.db.rollback()
            logger.error(f"生成设备 Token 失败: {str(e)}")
            raise

    # ========== 导入设备（保持不变）==========
    async def import_devices_from_file(self, file_content: bytes, filename: str,
                                       operator_id: int) -> DeviceImportResultVO:
        """从文件导入设备"""
        try:
            if filename.endswith('.csv'):
                df = pd.read_csv(io.BytesIO(file_content))
            elif filename.endswith(('.xlsx', '.xls')):
                df = pd.read_excel(io.BytesIO(file_content))
            else:
                raise ValueError("不支持的文件格式，仅支持 CSV 和 Excel 文件")

            required_columns = ['device_name', 'sn']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                raise ValueError(f"文件缺少必需字段: {', '.join(missing_columns)}")

            existing_sns = await DeviceDao.get_existing_sns(self.db)
            existing_sns_set = set(existing_sns)
            has_device_id_column = 'device_id' in df.columns

            success_count = 0
            fail_count = 0
            fail_items = []
            devices_to_create = []
            batch_sns_set = set()
            batch_device_ids_set = set()

            for index, row in df.iterrows():
                row_num = index + 2

                try:
                    sn = str(row['sn']).strip()
                    device_name = str(row['device_name']).strip()

                    if not sn:
                        raise ValueError("序列号不能为空")
                    if not device_name:
                        raise ValueError("设备名称不能为空")

                    if sn in existing_sns_set:
                        raise ValueError(f"序列号 '{sn}' 已存在")
                    if sn in batch_sns_set:
                        raise ValueError(f"序列号 '{sn}' 在同一文件中重复")

                    device_id = None
                    if has_device_id_column and pd.notna(row.get('device_id')):
                        device_id = int(row['device_id'])
                        if device_id <= 0:
                            raise ValueError(f"设备ID必须大于0，当前值: {device_id}")

                        existing_device = await DeviceDao.get_device_by_id(self.db, device_id)
                        if existing_device:
                            raise ValueError(f"设备ID '{device_id}' 已存在")

                        if device_id in batch_device_ids_set:
                            raise ValueError(f"设备ID '{device_id}' 在同一文件中重复")

                        batch_device_ids_set.add(device_id)

                    device_data = {
                        'device_name': device_name,
                        'sn': sn,
                        'model': str(row.get('model', '')).strip() if pd.notna(row.get('model')) else None,
                        'status': int(row.get('status', 1)) if pd.notna(row.get('status')) else 1,
                        'online_status': str(row.get('online_status', 'offline')).strip() if pd.notna(
                            row.get('online_status')) else 'offline',
                        'allow_access': int(row.get('allow_access', 1)) if pd.notna(row.get('allow_access')) else 1,
                        'create_by': operator_id,
                        'update_by': operator_id
                    }

                    if device_id:
                        device_data['device_id'] = device_id

                    if 'user_id' in df.columns and pd.notna(row.get('user_id')):
                        try:
                            user_id = int(row['user_id'])
                            user = await UserDao.get_user_detail_by_id(self.db, user_id)
                            if user and user.get('user_basic_info') and user.get('user_basic_info').status != '0':
                                device_data['user_id'] = user_id
                                device_data['bind_time'] = datetime.now()
                            else:
                                logger.warning(f"第 {row_num} 行：用户ID {user_id} 不存在或已停用，跳过绑定")
                        except (ValueError, TypeError):
                            pass

                    devices_to_create.append(device_data)
                    batch_sns_set.add(sn)
                    success_count += 1

                except Exception as e:
                    fail_count += 1
                    fail_items.append({
                        'row': row_num,
                        'sn': str(row.get('sn', '')).strip(),
                        'device_name': str(row.get('device_name', '')).strip(),
                        'error': str(e)
                    })
                    logger.warning(f"导入第 {row_num} 行失败: {str(e)}")

            if devices_to_create:
                created_devices = await DeviceDao.batch_create_devices(self.db, devices_to_create)
                await self.db.commit()

                for device_data, device in zip(devices_to_create, created_devices):
                    if device_data.get('user_id'):
                        try:
                            bind_history_data = {
                                'device_id': device.device_id,
                                'user_id': device_data['user_id'],
                                'bind_time': device_data['bind_time'],
                                'operator_id': operator_id
                            }
                            await DeviceDao.create_bind_history(self.db, bind_history_data)
                        except Exception as bind_error:
                            logger.warning(f"创建设备 {device.device_id} 绑定历史失败: {str(bind_error)}")

                await self.db.commit()

            logger.info(f"设备导入完成: 成功 {success_count} 条，失败 {fail_count} 条")

            return DeviceImportResultVO(
                success_count=success_count,
                fail_count=fail_count,
                fail_items=fail_items
            )

        except Exception as e:
            await self.db.rollback()
            logger.error(f"导入设备失败: {str(e)}")
            raise

    # ========== 新增：获取设备人设配置（2026年1月新增）==========
    async def get_device_persona_config(self, device_id: str) -> Optional[DevicePersonaConfigResponseVO]:
        """
        根据设备ID获取个性化配置（音色、名字等）
        """
        try:
            config = await DeviceDao.get_device_persona_config_by_device_id(self.db, device_id)
            if config:
                return DevicePersonaConfigResponseVO.from_orm(config)
            return None
        except Exception as e:
            logger.error(f"获取设备人设配置失败 (device_id={device_id}): {str(e)}")
            raise

    # ========== 新增：保存设备人设配置（2026年1月新增）==========
    async def save_device_persona_config(self, config: DevicePersonaConfigVO,
                                     operator_id: int) -> DevicePersonaConfigResponseVO:
        """
        保存设备的个性化设置（名字、音色等）
        如果不存在则插入，存在则更新（无版本控制）
        """
        try:
            existing = await DeviceDao.get_device_persona_config_by_device_id(self.db, config.device_id)

            # 只使用表中实际存在的字段
            config_dict = config.dict(exclude_unset=True)
            
            if existing:
                # 直接更新，不检查版本
                updated_config = await DeviceDao.update_device_persona_config(
                    self.db, config.device_id, config_dict
                )
            else:
                # 插入
                updated_config = await DeviceDao.create_device_persona_config(
                    self.db, config_dict
                )

            await self.db.commit()
            await self.db.refresh(updated_config)
            return updated_config

        except Exception as e:
            await self.db.rollback()
            logger.error(f"保存设备人设配置失败 (device_id={config.device_id}): {str(e)}")
            raise