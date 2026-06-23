# AgriGuard

AgriGuard 是一个面向农业病虫害防治场景的全栈 Web 平台，覆盖虫害识别、防治建议、地块管理、任务调度、作业日志追溯和短期风险预测等核心流程。

这个仓库是项目的 **公开版（public edition）**。与原始内部仓库相比，这里已经移除了或替换了以下内容：

- 内部课程过程材料
- 团队任务流转记录
- 本地环境文件与私有配置
- 大体积模型权重
- 原始知识库 PDF 与生成索引

## 技术栈

- 前端：Vue 3、Vite、Element Plus、ECharts
- 后端：Django、Django REST Framework、Simple JWT
- 数据层：MySQL、Redis、Celery
- AI 相关：YOLO 识别链路、RAG 式防治建议、规则型风险预测

## 核心能力

- 虫害识别：上传田间图片，返回虫害类别与置信度。
- 防治建议：基于本地知识记录和可选 RAG 资产生成结构化方案。
- 地块与工人管理：维护地块、工人档案和角色用户。
- 任务调度：创建、分配、跟踪并完成防治任务。
- 作业日志：自动汇聚作业记录并支持导出。
- 风险预测：基于历史识别记录和天气信号估算未来 7 日风险。

## 仓库结构

```text
backend/    Django API、业务逻辑、数据模型、AI 服务接入
frontend/   面向农户 / 管理员 / 工人的 Vue Web 应用
scripts/    本地开发用 PowerShell 脚本
docs/       公开版仓库说明
```

## 公开版说明

- 仓库不包含 `backend/.env`，请从 `backend/.env.example` 复制生成。
- 仓库不包含模型权重和私有推理资产。
- 仓库不包含原始知识库 PDF、`faiss.index` 和 `metadata.json`。
- 仓库不包含内部任务看板、冲刺文档、会议纪要和课堂交付材料。

## 快速开始

### 1. 环境要求

- Python 3.10 or 3.11
- Node.js 18+
- MySQL 8.0

### 2. 安装依赖

在仓库根目录执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\scripts\setup-dev.ps1
```

### 3. 配置后端环境

```powershell
Copy-Item backend\.env.example backend\.env
```

然后按需修改 `backend/.env`：

- 首次运行建议保持 mock 模式开启
- 将 `DB_PASSWORD` 改为你的本地 MySQL 密码
- 如有需要，可继续调整 `DB_NAME`、`DB_USER`、`DB_HOST`、`DB_PORT`

### 4. 初始化数据库

```powershell
.\scripts\sync-db.ps1
```

脚本会执行迁移，并创建本地演示账号：

- `farmer01`
- `manager01`
- `worker01`

默认密码：

```text
123456
```

### 5. 启动项目

启动后端：

```powershell
.\scripts\start-backend.ps1
```

启动前端：

```powershell
.\scripts\start-frontend.ps1
```

默认本地地址：

- Frontend: `http://localhost:5173`
- Backend health check: `http://127.0.0.1:8000/api/v1/health/`

## 可选 AI 资产

公开版默认可以在不携带私有或大体积资产的情况下运行：

- 识别：如未提供自有 YOLO 权重，请保持 `USE_MOCK_INFERENCE=true`
- 防治建议：如未提供索引资产或自建知识文档，请保持 `USE_MOCK_RAG=true`
- 天气：可直接使用 mock 天气，或切换到内置 Open-Meteo 接入

补充说明：

- [docs/README.md](docs/README.md)
- [backend/data/knowledge/README.md](backend/data/knowledge/README.md)
- [backend/models/README.md](backend/models/README.md)

## API 概览

主要后端路由分组：

- `/api/v1/auth/*`
- `/api/v1/fields/`
- `/api/v1/recognition`
- `/api/v1/treatment/{pest_type}`
- `/api/v1/tasks`
- `/api/v1/logs`
- `/api/v1/prediction/`
- `/api/v1/stats/dashboard`
- `/api/v1/workers/`

## 当前定位

这个公开仓库主要面向代码阅读、本地实验和二次开发。如果你要把它用于正式部署，仍然需要补齐自己的环境配置、模型资产、数据治理和安全加固方案。
