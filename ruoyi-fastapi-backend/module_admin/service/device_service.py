#service/device_service
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
import pandas as pd
import io
import uuid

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
    DeviceImportResultVO
)
from utils.log_util import logger


class DeviceService:
    """设备管理服务"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_device_list(self, query: DeviceQueryVO, include_deleted: bool = False) -> DeviceListVO:
        """获取设备列表（分页）"""
        try:
            # 计算偏移量：页码从1开始，所以需要减1
            offset = (query.page_num - 1) * query.page_size

            if include_deleted:
                # 包含已删除的设备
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
                # 不包含已删除的设备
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

            # 计算总页数
            total_pages = (total + query.page_size - 1) // query.page_size if query.page_size > 0 else 0

            # 转换为响应VO列表 - 确保包含 is_deleted 字段
            items = []
            for device in devices:
                # 使用 from_orm 或手动构建 DeviceResponseVO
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
            # 1. 检查序列号是否已存在
            existing_device = await DeviceDao.get_device_by_sn(self.db, device_data.sn)
            if existing_device:
                raise ValueError(f"序列号 {device_data.sn} 已存在")

            # 2. 如果提供了自定义 device_id，检查是否已存在
            if device_data.device_id:
                exists = await DeviceDao.check_device_id_exists(self.db, device_data.device_id)
                if exists:
                    raise ValueError(f"设备ID {device_data.device_id} 已存在")

            # 3. 准备创建设备的数据
            device_dict = device_data.dict(exclude_unset=True)
            device_dict.update({
                'create_by': operator_id,
                'update_by': operator_id,
                'create_time': datetime.now(),
                'update_time': datetime.now(),
            })

            # 4. 如果提供了 user_id，设置绑定时间
            if device_data.user_id:
                device_dict['bind_time'] = datetime.now()

            # 5. 创建设备
            device = await DeviceDao.create_device(self.db, device_dict)

            # 6. 如果绑定了用户，记录绑定历史
            if device_data.user_id:
                bind_history_data = {
                    'device_id': device.device_id,
                    'user_id': device_data.user_id,
                    'bind_time': datetime.now(),
                    'operator_id': operator_id,
                }
                await DeviceDao.create_bind_history(self.db, bind_history_data)

            await self.db.commit()

            # 7. 刷新设备对象以获取最新的状态
            await self.db.refresh(device)  # 使用 refresh 而不是重新查询

            # 8. 直接返回 device 对象转换的 VO
            return DeviceResponseVO.from_orm(device)

        except Exception as e:
            await self.db.rollback()
            logger.error(f"创建设备失败: {str(e)}", exc_info=True)
            raise

    async def update_device(self, device_id: int, update_data: DeviceUpdateVO, operator_id: int) -> Optional[
        DeviceResponseVO]:
        """更新设备信息"""
        try:
            # 1. 检查设备是否存在且未删除
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return None

            # 2. 处理绑定用户逻辑
            current_user_id = device.user_id
            new_user_id = update_data.user_id

            # 准备更新数据
            update_dict = update_data.model_dump(exclude_none=True)
            update_dict.update({
                'update_by': operator_id,
                'update_time': datetime.now()
            })

            # 3. 处理用户绑定变化
            if new_user_id != current_user_id:
                # 如果当前有绑定用户，先解绑
                if current_user_id:
                    await self._unbind_user_internal(
                        device_id=device_id,
                        current_user_id=current_user_id,
                        operator_id=operator_id,
                        reason="更新设备时自动解绑"
                    )

                # 如果新的用户ID不为None，则绑定新用户
                if new_user_id:
                    update_dict['bind_time'] = datetime.now()
                    # 创建绑定历史记录
                    bind_history_data = {
                        'device_id': device_id,
                        'user_id': new_user_id,
                        'bind_time': datetime.now(),
                        'operator_id': operator_id
                    }
                    await DeviceDao.create_bind_history(self.db, bind_history_data)

            # 4. 更新设备信息
            success = await DeviceDao.update_device(self.db, device_id, update_dict)
            if not success:
                return None

            await self.db.commit()

            # 5. 获取更新后的设备信息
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
            # 检查设备是否存在
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return False

            # 执行软删除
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
            # 1. 检查设备是否存在且未删除
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return False

            if not device.user_id:
                return False  # 设备未绑定用户

            # 2. 获取当前绑定的用户ID
            current_user_id = device.user_id

            # 3. 执行解绑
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
            # 1. 更新设备绑定信息（清空绑定）
            update_data = {
                'user_id': None,
                'bind_time': None,
                'update_by': operator_id,
                'update_time': datetime.now()
            }

            success = await DeviceDao.update_device(self.db, device_id, update_data)
            if not success:
                return False

            # 2. 更新绑定历史记录（设置解绑时间）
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
            # 1. 检查设备是否存在且未删除
            device = await DeviceDao.get_device_by_id(self.db, device_id)
            if not device:
                return False

            # 2. 检查用户是否存在（已在controller层检查）

            # 3. 如果设备已绑定其他用户，先解绑
            if device.user_id and device.user_id != user_id:
                await self._unbind_user_internal(
                    device_id=device_id,
                    current_user_id=device.user_id,
                    operator_id=operator_id,
                    reason="重新绑定前自动解绑"
                )

            # 4. 更新设备绑定信息
            update_data = {
                'user_id': user_id,
                'bind_time': datetime.now(),
                'update_by': operator_id,
                'update_time': datetime.now()
            }

            success = await DeviceDao.update_device(self.db, device_id, update_data)
            if not success:
                return False

            # 5. 创建绑定历史记录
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

    async def import_devices_from_file(self, file_content: bytes, filename: str,
                                       operator_id: int) -> DeviceImportResultVO:
        """从文件导入设备"""
        try:
            # 根据文件类型读取数据
            if filename.endswith('.csv'):
                df = pd.read_csv(io.BytesIO(file_content))
            elif filename.endswith(('.xlsx', '.xls')):
                df = pd.read_excel(io.BytesIO(file_content))
            else:
                raise ValueError("不支持的文件格式，仅支持 CSV 和 Excel 文件")

            # 检查必需字段
            required_columns = ['device_name', 'sn']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                raise ValueError(f"文件缺少必需字段: {', '.join(missing_columns)}")

            # 获取现有SN和device_id
            existing_sns = await DeviceDao.get_existing_sns(self.db)
            existing_sns_set = set(existing_sns)

            # 检查文件中是否有device_id列
            has_device_id_column = 'device_id' in df.columns

            # 处理数据
            success_count = 0
            fail_count = 0
            fail_items = []
            devices_to_create = []
            batch_sns_set = set()  # 用于检查同一批中的重复SN
            batch_device_ids_set = set()  # 用于检查同一批中的重复device_id

            for index, row in df.iterrows():
                row_num = index + 2  # Excel/CSV 从第2行开始是数据

                try:
                    # 提取和验证数据
                    sn = str(row['sn']).strip()
                    device_name = str(row['device_name']).strip()

                    if not sn:
                        raise ValueError("序列号不能为空")
                    if not device_name:
                        raise ValueError("设备名称不能为空")

                    # 检查SN是否重复
                    if sn in existing_sns_set:
                        raise ValueError(f"序列号 '{sn}' 已存在")
                    if sn in batch_sns_set:
                        raise ValueError(f"序列号 '{sn}' 在同一文件中重复")

                    # 检查device_id是否重复（如果提供了）
                    device_id = None
                    if has_device_id_column and pd.notna(row.get('device_id')):
                        device_id = int(row['device_id'])
                        if device_id <= 0:
                            raise ValueError(f"设备ID必须大于0，当前值: {device_id}")

                        # 检查是否已存在
                        existing_device = await DeviceDao.get_device_by_id(self.db, device_id)
                        if existing_device:
                            raise ValueError(f"设备ID '{device_id}' 已存在")

                        # 检查同批次是否重复
                        if device_id in batch_device_ids_set:
                            raise ValueError(f"设备ID '{device_id}' 在同一文件中重复")

                        batch_device_ids_set.add(device_id)

                    # 构建设备数据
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

                    # 添加device_id（如果提供了）
                    if device_id:
                        device_data['device_id'] = device_id

                    # 可选：如果有user_id字段，可以绑定用户
                    if 'user_id' in df.columns and pd.notna(row.get('user_id')):
                        try:
                            user_id = int(row['user_id'])
                            # 检查用户是否存在
                            user = await UserDao.get_user_detail_by_id(self.db, user_id)
                            if user and user.get('user_basic_info') and user.get('user_basic_info').status != '0':
                                device_data['user_id'] = user_id
                                device_data['bind_time'] = datetime.now()
                            else:
                                logger.warning(f"第 {row_num} 行：用户ID {user_id} 不存在或已停用，跳过绑定")
                        except (ValueError, TypeError):
                            # user_id格式错误，但不影响设备创建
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

            # 批量创建设备
            if devices_to_create:
                created_devices = await DeviceDao.batch_create_devices(self.db, devices_to_create)
                await self.db.commit()

                # 为有绑定用户的设备创建绑定历史记录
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

                # 提交绑定历史记录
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