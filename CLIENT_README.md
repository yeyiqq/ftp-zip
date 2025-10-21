# 部署客户端使用说明

## 功能概述

`deploy_client.py` 是一个命令行工具，用于将本地文件夹中的压缩文件（zip、tar等）自动发送到部署服务器。

## 安装依赖

```bash
pip install -r requirements.txt
```

## 基本使用方法

### 1. 检查服务器健康状态
```bash
python deploy_client.py --health
```

### 2. 列出服务器上已部署的项目
```bash
python deploy_client.py --list
```

### 3. 部署当前目录下的所有压缩文件
```bash
python deploy_client.py
```

### 4. 部署指定目录下的文件
```bash
python deploy_client.py --dir /path/to/your/files
```

### 5. 使用项目名称前缀
```bash
python deploy_client.py --project-prefix myproject
```

### 6. 指定不同的服务器地址
```bash
python deploy_client.py --server http://192.168.1.138:9421
```

### 7. 详细输出模式
```bash
python deploy_client.py --verbose
```

## 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--server` | 服务器地址 | `http://192.168.1.138:9421` |
| `--dir` | 监控的文件夹路径 | `.` (当前目录) |
| `--project-prefix` | 项目名称前缀 | 无 |
| `--list` | 列出服务器上已部署的项目 | - |
| `--health` | 检查服务器健康状态 | - |
| `--verbose` | 详细输出 | - |

## 支持的压缩格式

- `.zip`
- `.tar`
- `.tar.gz`
- `.tgz`
- `.tar.bz2`
- `.tbz2`

## 功能特性

### 自动重试机制
- 网络错误时自动重试（最多3次）
- 使用指数退避策略
- 详细的错误日志

### 进度显示
- 显示部署进度
- 实时状态更新
- 部署结果统计

### 日志记录
- 控制台输出
- 日志文件记录 (`deploy_client.log`)
- 支持详细模式

### 错误处理
- 服务器健康检查
- 文件验证
- 网络超时处理

## 使用示例

### 示例1：部署当前目录所有文件
```bash
# 检查服务器状态
python deploy_client.py --health

# 部署所有压缩文件
python deploy_client.py
```

### 示例2：部署指定目录，使用前缀
```bash
python deploy_client.py --dir /home/user/projects --project-prefix prod --verbose
```

### 示例3：查看已部署的项目
```bash
python deploy_client.py --list
```

## 输出示例

```
2025-01-21 15:30:00,123 - INFO - 部署客户端初始化完成
2025-01-21 15:30:00,124 - INFO - 服务器地址: http://192.168.1.138:9421
2025-01-21 15:30:00,125 - INFO - 监控目录: /home/user/projects
2025-01-21 15:30:00,126 - INFO - 找到 3 个压缩文件
2025-01-21 15:30:00,127 - INFO - 开始部署 3 个文件...
2025-01-21 15:30:00,128 - INFO - 进度: 1/3
2025-01-21 15:30:00,129 - INFO - 开始部署文件: app.zip -> app
2025-01-21 15:30:05,130 - INFO - ✅ 部署成功: app
2025-01-21 15:30:05,131 - INFO -    部署路径: /opt/deploy/app
2025-01-21 15:30:05,132 - INFO - 部署完成: 成功 3 个，失败 0 个，总计 3 个
```

## 注意事项

1. 确保服务器地址正确且可访问
2. 确保有足够的磁盘空间
3. 大文件上传可能需要较长时间
4. 网络不稳定时建议使用详细模式查看错误信息

## 故障排除

### 连接失败
- 检查服务器地址是否正确
- 确认服务器是否运行
- 检查网络连接

### 权限错误
- 确保对目标目录有写权限
- 检查文件是否被其他程序占用

### 文件格式不支持
- 确认文件扩展名在支持列表中
- 检查文件是否损坏
