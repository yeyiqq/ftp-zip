#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
部署API服务 - 接收压缩包并解压到部署目录
"""

import os
import zipfile
import tarfile
import shutil
import tempfile
from pathlib import Path
from typing import Optional
import logging

from fastapi import FastAPI, File, UploadFile, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager

# 配置日志
def setup_logging():
    """设置日志配置，优先使用当前目录的日志文件"""
    log_dir = os.getenv('LOG_DIR', './logs')
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, 'deploy-api.log')
    
    # 尝试创建日志文件，如果失败则只使用控制台输出
    try:
        handlers = [
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    except PermissionError:
        # 如果没有权限创建日志文件，只使用控制台输出
        handlers = [logging.StreamHandler()]
        print(f"警告：无法创建日志文件 {log_file}，将只使用控制台输出")
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=handlers
    )

# 初始化日志
setup_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    ensure_deploy_dir()
    logger.info("部署API服务启动完成")
    yield
    # 关闭时执行（如果需要清理资源）
    logger.info("部署API服务关闭")

app = FastAPI(
    title="部署API服务",
    description="用于接收压缩包并解压到部署目录的API服务",
    version="1.0.0",
    lifespan=lifespan
)

# 配置
DEPLOY_DIR = os.getenv('DEPLOY_DIR', './deploy')  # 部署目录，默认使用当前目录下的deploy文件夹
MAX_FILE_SIZE = int(os.getenv('MAX_FILE_SIZE', '500')) * 1024 * 1024  # 默认500MB，可通过环境变量配置
ALLOWED_EXTENSIONS = {'.zip', '.tar', '.tar.gz', '.tgz', '.tar.bz2', '.tbz2'}

class DeployResponse(BaseModel):
    success: bool
    message: str
    deploy_path: Optional[str] = None

def ensure_deploy_dir():
    """确保部署目录存在"""
    try:
        Path(DEPLOY_DIR).mkdir(parents=True, exist_ok=True)
        logger.info(f"部署目录已确保存在: {DEPLOY_DIR}")
    except PermissionError as e:
        logger.error(f"无法创建部署目录 {DEPLOY_DIR}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"无法创建部署目录，请检查权限或使用 DEPLOY_DIR 环境变量指定其他目录"
        )
    except Exception as e:
        logger.error(f"创建部署目录时发生错误: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"部署目录初始化失败: {str(e)}"
        )

def is_allowed_file(filename: str) -> bool:
    """检查文件扩展名是否允许"""
    return any(filename.lower().endswith(ext) for ext in ALLOWED_EXTENSIONS)

def extract_archive(file_path: Path, extract_to: Path) -> bool:
    """解压文件到指定目录，智能处理目录结构避免多创建一层"""
    try:
        if file_path.suffix.lower() == '.zip':
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                # 检查压缩包内的目录结构
                members = zip_ref.namelist()
                if not members:
                    logger.warning(f"压缩包 {file_path.name} 为空")
                    return False
                
                # 分析根目录结构
                root_dirs = set()
                for member in members:
                    if '/' in member:
                        root_dir = member.split('/')[0]
                        root_dirs.add(root_dir)
                    else:
                        # 直接文件，没有目录结构
                        root_dirs.add('')
                
                # 如果所有文件都在同一个根目录下，则去掉这个根目录
                if len(root_dirs) == 1 and list(root_dirs)[0]:
                    # 重写成员路径，去掉根目录
                    new_members = {}
                    for member in members:
                        if member.startswith(list(root_dirs)[0] + '/'):
                            new_path = member[len(list(root_dirs)[0]) + 1:]
                            if new_path:  # 确保不是空路径
                                new_members[member] = new_path
                        else:
                            new_members[member] = member
                    
                    # 解压到临时目录然后移动文件
                    import tempfile
                    with tempfile.TemporaryDirectory() as temp_dir:
                        zip_ref.extractall(temp_dir)
                        temp_extract_dir = Path(temp_dir) / list(root_dirs)[0]
                        if temp_extract_dir.exists():
                            # 移动所有内容到目标目录
                            for item in temp_extract_dir.rglob('*'):
                                if item.is_file():
                                    relative_path = item.relative_to(temp_extract_dir)
                                    target_file = extract_to / relative_path
                                    target_file.parent.mkdir(parents=True, exist_ok=True)
                                    shutil.copy2(item, target_file)
                                elif item.is_dir():
                                    relative_path = item.relative_to(temp_extract_dir)
                                    target_dir = extract_to / relative_path
                                    target_dir.mkdir(parents=True, exist_ok=True)
                        else:
                            # 如果临时目录不存在，直接解压
                            zip_ref.extractall(extract_to)
                else:
                    # 直接解压，保持原有结构
                    zip_ref.extractall(extract_to)
                    
        elif file_path.suffix.lower() in ['.tar', '.gz', '.bz2'] or \
             file_path.name.endswith(('.tar.gz', '.tgz', '.tar.bz2', '.tbz2')):
            mode = 'r'
            if file_path.name.endswith('.tar.gz') or file_path.name.endswith('.tgz'):
                mode = 'r:gz'
            elif file_path.name.endswith('.tar.bz2') or file_path.name.endswith('.tbz2'):
                mode = 'r:bz2'
            
            with tarfile.open(file_path, mode) as tar_ref:
                # 检查tar包内的目录结构
                members = tar_ref.getnames()
                if not members:
                    logger.warning(f"压缩包 {file_path.name} 为空")
                    return False
                
                # 分析根目录结构
                root_dirs = set()
                for member in members:
                    if '/' in member:
                        root_dir = member.split('/')[0]
                        root_dirs.add(root_dir)
                    else:
                        root_dirs.add('')
                
                # 如果所有文件都在同一个根目录下，则去掉这个根目录
                if len(root_dirs) == 1 and list(root_dirs)[0]:
                    # 解压到临时目录然后移动文件
                    import tempfile
                    with tempfile.TemporaryDirectory() as temp_dir:
                        tar_ref.extractall(temp_dir)
                        temp_extract_dir = Path(temp_dir) / list(root_dirs)[0]
                        if temp_extract_dir.exists():
                            # 移动所有内容到目标目录
                            for item in temp_extract_dir.rglob('*'):
                                if item.is_file():
                                    relative_path = item.relative_to(temp_extract_dir)
                                    target_file = extract_to / relative_path
                                    target_file.parent.mkdir(parents=True, exist_ok=True)
                                    shutil.copy2(item, target_file)
                                elif item.is_dir():
                                    relative_path = item.relative_to(temp_extract_dir)
                                    target_dir = extract_to / relative_path
                                    target_dir.mkdir(parents=True, exist_ok=True)
                        else:
                            # 如果临时目录不存在，直接解压
                            tar_ref.extractall(extract_to)
                else:
                    # 直接解压，保持原有结构
                    tar_ref.extractall(extract_to)
        else:
            return False
        
        logger.info(f"成功解压文件 {file_path.name} 到 {extract_to}")
        return True
    except Exception as e:
        logger.error(f"解压文件失败: {e}")
        return False


@app.get("/")
async def root():
    """健康检查接口"""
    return {"message": "部署API服务运行正常", "status": "healthy"}

@app.get("/health")
async def health_check():
    """详细的健康检查"""
    return {
        "status": "healthy",
        "deploy_dir": DEPLOY_DIR,
        "deploy_dir_exists": os.path.exists(DEPLOY_DIR),
        "max_file_size_mb": MAX_FILE_SIZE // (1024 * 1024),
        "allowed_extensions": list(ALLOWED_EXTENSIONS)
    }

@app.post("/deploy", response_model=DeployResponse)
async def deploy_package(
    file: UploadFile = File(...),
    project_name: Optional[str] = None
):
    """
    部署压缩包接口
    
    Args:
        file: 上传的压缩包文件
        project_name: 可选的项目名称，用于创建子目录
    
    Returns:
        部署结果信息
    """
    try:
        # 验证文件
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="未提供文件名"
            )
        
        if not is_allowed_file(file.filename):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件格式。支持的格式: {', '.join(ALLOWED_EXTENSIONS)}"
            )
        
        # 读取文件内容
        content = await file.read()
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"文件过大，最大允许 {MAX_FILE_SIZE // (1024 * 1024)}MB"
            )
        
        # 生成项目名称（如果没有提供）
        if not project_name:
            project_name = Path(file.filename).stem
        
        # 创建临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            temp_file.write(content)
            temp_file_path = Path(temp_file.name)
        
        try:
            # 创建部署目标目录
            deploy_target = Path(DEPLOY_DIR) / project_name
            deploy_target.mkdir(parents=True, exist_ok=True)
            
            # 解压文件
            if extract_archive(temp_file_path, deploy_target):
                logger.info(f"成功部署项目 {project_name} 到 {deploy_target}")
                return DeployResponse(
                    success=True,
                    message=f"项目 {project_name} 部署成功",
                    deploy_path=str(deploy_target)
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="文件解压失败"
                )
        
        finally:
            # 清理临时文件
            if temp_file_path.exists():
                temp_file_path.unlink()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"部署过程中发生错误: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"部署失败: {str(e)}"
        )

@app.delete("/deploy/{project_name}")
async def remove_project(project_name: str):
    """
    删除已部署的项目
    
    Args:
        project_name: 要删除的项目名称
    
    Returns:
        删除结果
    """
    try:
        project_path = Path(DEPLOY_DIR) / project_name
        
        if not project_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"项目 {project_name} 不存在"
            )
        
        # 删除项目目录
        shutil.rmtree(project_path)
        logger.info(f"成功删除项目 {project_name}")
        
        return DeployResponse(
            success=True,
            message=f"项目 {project_name} 删除成功"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除项目时发生错误: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除失败: {str(e)}"
        )

@app.get("/deploy")
async def list_projects():
    """
    列出所有已部署的项目
    
    Returns:
        项目列表
    """
    try:
        if not os.path.exists(DEPLOY_DIR):
            return {"projects": []}
        
        projects = []
        for item in Path(DEPLOY_DIR).iterdir():
            if item.is_dir():
                projects.append({
                    "name": item.name,
                    "path": str(item),
                    "created": item.stat().st_ctime,
                    "modified": item.stat().st_mtime
                })
        
        return {"projects": projects}
    
    except Exception as e:
        logger.error(f"列出项目时发生错误: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取项目列表失败: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=9421,
        reload=False,
        log_level="info"
    )
