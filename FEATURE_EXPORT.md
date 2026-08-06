# FEATURE_EXPORT.md - 数据库查询工具功能说明

本文档整合了数据库查询工具的所有功能说明，包括：查询结果导出功能、自然语言转 SQL（NL2SQL）功能、环境配置、API 设计以及常见问题排查。

---

## 目录

1. [功能概述](#1-功能概述)
2. [导出功能设计思路](#2-导出功能设计思路)
3. [自然语言转 SQL 功能](#3-自然语言转-sql-功能)
4. [环境配置说明](#4-环境配置说明)
5. [API 接口设计](#5-api-接口设计)
6. [前端交互设计](#6-前端交互设计)
7. [错误处理与排查](#7-错误处理与排查)
8. [扩展性](#8-扩展性)

---

## 1. 功能概述

本数据库查询工具在基础查询能力之上，新增了以下核心功能：

| 功能模块 | 描述 |
| --- | --- |
| **查询结果导出** | 支持将查询结果导出为 CSV 和 JSON 两种格式 |
| **一键查询并导出** | "执行查询" + "导出结果" 一键完成 |
| **AI 导出建议** | 查询成功后 AI 助手主动询问是否需要导出 |
| **自然语言转 SQL** | 用户输入自然语言，自动生成对应 SQL 查询 |
| **后端导出 API** | 提供服务端导出接口，支持第三方系统集成 |

---

## 2. 导出功能设计思路

### 2.1 核心设计原则

- **可复用性**: 导出逻辑抽象为独立工具函数，供多个页面复用
- **自动化**: 支持一键"执行查询+导出"，减少操作步骤
- **智能交互**: 查询成功后自动弹出 AI 建议，引导用户导出
- **前后端协同**: 前端提供即时导出，后端提供服务端导出 API

### 2.2 架构分层

```
┌─────────────────────────────────────────────────────────┐
│  用户界面层 (UI Layer)                                   │
│  ├── Home.tsx:                                           │
│  │   ├── 查询编辑器旁 "查询并导出" 按钮 (下拉菜单)        │
│  │   ├── 结果卡片 "EXECUTE & EXPORT" 下拉菜单            │
│  │   ├── 结果卡片 EXPORT CSV / EXPORT JSON 按钮          │
│  │   └── AI 建议卡片 (查询后自动弹出)                     │
│  └── execute.tsx:                                        │
│      └── "EXPORT" 下拉菜单按钮                           │
├─────────────────────────────────────────────────────────┤
│  工具函数层 (Utility Layer)                              │
│  └── exportUtils.tsx: 统一的导出逻辑                     │
│      ├── exportToCSV()   - CSV 生成与下载               │
│      ├── exportToJSON()  - JSON 生成与下载              │
│      └── triggerExport() - 大数据集警告 + 触发导出      │
├─────────────────────────────────────────────────────────┤
│  API 层 (Backend Layer)                                  │
│  ├── POST /api/v1/dbs/{name}/query/export/csv           │
│  └── POST /api/v1/dbs/{name}/query/export/json          │
└─────────────────────────────────────────────────────────┘
```

### 2.3 导出格式支持

#### CSV 格式
- 使用标准 CSV 格式，支持逗号、引号、换行符的正确转义
- 空值处理为空白字符串
- 文件名格式: `{数据库名}_{时间戳}.csv`

#### JSON 格式
- 使用缩进格式化的 JSON (indent=2)
- 支持非 ASCII 字符 (ensure_ascii=False)
- 文件名格式: `{数据库名}_{时间戳}.json`

### 2.4 自动化步骤（一键查询并导出）

**1. 查询编辑器旁的"查询并导出"按钮**
- 位置：QUERY EDITOR 卡片右上角，EXECUTE 按钮左侧
- 交互：点击按钮弹出下拉菜单，选择 CSV 或 JSON 格式
- 效果：一键完成「执行 SQL 查询 + 自动下载文件」

```
┌──────────────────────────────────────────────────────────────────────┐
│  QUERY EDITOR                                           [查询并导出 ▾] [▶ EXECUTE] │
└──────────────────────────────────────────────────────────────────────┘
```

下拉菜单选项：
- 查询并导出 CSV
- 查询并导出 JSON

**2. 结果卡片的 "EXECUTE & EXPORT" 下拉菜单**
- 位置：RESULTS 卡片右上角
- 功能：重新执行当前 SQL 并导出文件

**3. 后端一键导出 API**
- `POST /api/v1/dbs/{name}/query/export/csv` - 执行查询 + 返回 CSV 文件流
- `POST /api/v1/dbs/{name}/query/export/json` - 执行查询 + 返回 JSON 文件流
- 适合自动化脚本或第三方系统调用

---

## 3. 自然语言转 SQL 功能

### 3.1 功能说明

用户可输入自然语言描述（如"查询用户表中所有年龄大于 18 的用户"），系统自动调用大模型 API 生成对应的 SQL 语句，并显示在查询编辑器中供用户确认和执行。

### 3.2 实现位置

- **后端服务**: [backend/app/services/nl2sql.py](file:///c:/工作资料/cursorTraining/dbEXP/geektime-bootcamp-ai-master/geektime-bootcamp-ai-master/w2/db_query/backend/app/services/nl2sql.py)
- **API 端点**: `POST /api/v1/dbs/{name}/query/natural`（[queries.py](file:///c:/工作资料/cursorTraining/dbEXP/geektime-bootcamp-ai-master/geektime-bootcamp-ai-master/w2/db_query/backend/app/api/v1/queries.py)）
- **配置文件**: [backend/.env](file:///c:/工作资料/cursorTraining/dbEXP/geektime-bootcamp-ai-master/geektime-bootcamp-ai-master/w2/db_query/backend/.env)

### 3.3 工作流程

1. 用户在前端选择目标数据库并刷新元数据
2. 用户在自然语言输入框输入查询意图
3. 后端获取数据库 schema 元数据作为上下文
4. 构建 system prompt（包含表结构、列信息、数据库方言规则）
5. 调用大模型 API 生成 SQL
6. 清理响应（移除 markdown 代码块标记）
7. 返回 SQL 语句和说明给前端

### 3.4 Prompt 设计要点

- **数据库方言感知**: 根据 PostgreSQL / MySQL 自动调整语法规则
- **安全约束**: 只允许 SELECT 查询，禁止 INSERT/UPDATE/DELETE/DROP
- **行数限制**: 强制包含 LIMIT 子句（最多 1000 行）
- **标识符规范**: MySQL 使用反引号，PostgreSQL 使用双引号
- **输出纯净**: 只返回 SQL，不带解释或 markdown

### 3.5 多格式响应兼容

后端 `nl2sql.py` 兼容多种 API 响应格式，以适配官方 OpenAI API 及各类代理网关：

```python
# 处理不同响应格式
if isinstance(raw_data, dict):
    # Standard OpenAI format
    if "choices" in raw_data:
        msg_content = raw_data["choices"][0]["message"].get("content")
        generated_sql = msg_content if msg_content else ""
    # Some proxies return the content directly
    elif "content" in raw_data:
        generated_sql = str(raw_data["content"] or "")
    # Some proxies return "result" or "text"
    elif "result" in raw_data:
        generated_sql = str(raw_data["result"] or "")
    elif "text" in raw_data:
        generated_sql = str(raw_data["text"] or "")
    else:
        generated_sql = json.dumps(raw_data, ensure_ascii=False)
elif isinstance(raw_data, str):
    generated_sql = raw_data.strip()
else:
    generated_sql = str(raw_data).strip()
```

### 3.6 多端点自动探测

为兼容不同代理网关的 URL 路径，后端会依次尝试以下端点：

1. `/v1/chat/completions`（标准 OpenAI 兼容路径，New API 网关常用）
2. `/chat/completions`
3. `/v1/completions`

只要返回 200 且 Content-Type 为 JSON 即采用该响应。

---

## 4. 环境配置说明

### 4.1 配置文件位置

配置文件位于 `backend/.env`，使用 Pydantic Settings 加载（见 [backend/app/config.py](file:///c:/工作资料/cursorTraining/dbEXP/geektime-bootcamp-ai-master/geektime-bootcamp-ai-master/w2/db_query/backend/app/config.py)）。

### 4.2 配置项说明

```env
# OpenAI API Key for natural language to SQL conversion
OPENAI_API_KEY=sk-your-api-key-here

# OpenAI API Base URL (可选，用于代理或私有部署的网关)
OPENAI_API_BASE=http://your-proxy-host:port

# 模型名称 (需与代理网关支持的模型一致)
OPENAI_MODEL=Qwen3.6-27B

# 可选: 自定义数据目录 (默认 ~/.db_query)
DB_QUERY_DATA_DIR=~/.db_query

# 日志级别 (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL=INFO

# CORS 来源 (逗号分隔，* 表示允许所有)
CORS_ORIGINS=*
```

### 4.3 当前生效配置示例

```env
OPENAI_API_KEY=sk-Q3obh8kjuyLE6G4y8lSF9jeTa45zqvtuhsBrKVUgvp9IZEvH
OPENAI_API_BASE=http://10.11.203.232:3030
OPENAI_MODEL=Qwen3.6-27B
DB_QUERY_DATA_DIR=~/.db_query
LOG_LEVEL=INFO
CORS_ORIGINS=*
```

### 4.4 配置注意事项

- `OPENAI_API_BASE` 仅填写到主机端口即可，**不要**带 `/v1` 后缀（代码会自动拼接端点）
- `OPENAI_MODEL` 必须是代理网关上真实可用的模型名称，否则会返回 `model_not_found`
- 修改 `.env` 后需**重启后端服务**才能生效
- `.env` 文件不应提交到版本控制（仓库内已提供 `.env.example` 作为模板）

---

## 5. API 接口设计

### 5.1 接口总览

| 方法 | 路径 | 功能 |
| --- | --- | --- |
| POST | `/api/v1/dbs/{name}/query` | 执行 SQL 查询 |
| GET | `/api/v1/dbs/{name}/history` | 获取查询历史 |
| POST | `/api/v1/dbs/{name}/query/natural` | 自然语言转 SQL |
| POST | `/api/v1/dbs/{name}/query/export/csv` | 执行查询并导出 CSV |
| POST | `/api/v1/dbs/{name}/query/export/json` | 执行查询并导出 JSON |

### 5.2 导出接口详解

#### 导出 CSV

```
POST /api/v1/dbs/{name}/query/export/csv
Content-Type: application/json

{
  "sql": "SELECT * FROM users LIMIT 100"
}
```

响应：`text/csv` 文件流，`Content-Disposition: attachment; filename={name}_{timestamp}.csv`

#### 导出 JSON

```
POST /api/v1/dbs/{name}/query/export/json
Content-Type: application/json

{
  "sql": "SELECT * FROM users LIMIT 100"
}
```

响应：`application/json` 文件流，`Content-Disposition: attachment; filename={name}_{timestamp}.json`

### 5.3 后端导出实现要点

```python
@router.post("/{name}/query/export/csv")
async def export_query_csv(name: str, input_data: QueryExportInput):
    # 1. 验证数据库连接
    # 2. 执行查询 (execute_query_with_service)
    # 3. CSV 生成 (csv.writer + io.StringIO)
    # 4. 返回 StreamingResponse
    return StreamingResponse(
        iter([csv_content.encode("utf-8")]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename={name}_{timestamp}.csv",
        },
    )
```

---

## 6. 前端交互设计

### 6.1 AI 导出建议卡片

- **触发时机**: 查询成功且有数据时**自动弹出**
- **位置**: 结果表格下方黄色提示卡片
- **内容**: 显示返回行数，主动询问用户是否需要导出

```
┌──────────────────────────────────────────────────────────────────┐
│  💡 AI Suggestion:  Query returned 150 rows.                     │
│  Would you like to export this data?                             │
│  [EXPORT CSV]  [EXPORT JSON]  [Dismiss]                          │
└──────────────────────────────────────────────────────────────────┘
```

用户操作：
- 点击 **EXPORT CSV**：立即导出当前结果为 CSV
- 点击 **EXPORT JSON**：立即导出当前结果为 JSON
- 点击 **Dismiss**：关闭建议卡片

### 6.2 大数据集警告

- 超过 10,000 行时弹出确认对话框
- 提醒用户可能消耗内存和时间

### 6.3 前端工具函数 (exportUtils.ts)

```typescript
export const exportToCSV = (options: ExportOptions) => {
  // CSV 生成逻辑
  // - 处理列名转义
  // - 处理特殊字符 (逗号、引号、换行)
  // - Blob 下载
};

export const exportToJSON = (options: ExportOptions) => {
  // JSON 生成逻辑
  // - JSON.stringify 格式化
  // - Blob 下载
};

export const triggerExport = (format, options, onExport) => {
  // 大数据集警告
  // - 超过 10,000 行显示 Modal.confirm
  // - 否则直接导出
};
```

### 6.4 用户体验流程

1. 用户输入 SQL 查询（或通过自然语言生成）
2. 点击 "EXECUTE" 或 "查询并导出"
3. 查询成功后:
   - 显示结果表格
   - 自动弹出 AI 建议卡片: "查询返回 X 行，是否需要导出？"
   - 用户可选择 CSV/JSON 导出或关闭建议
4. 或者用户可直接点击结果卡片的导出按钮

---

## 7. 错误处理与排查

### 7.1 常见错误及解决方案

| 错误信息 | 原因 | 解决方案 |
| --- | --- | --- |
| `Port could not be cast to integer value as 'port'` | 数据库连接 URL 格式错误 | 检查 URL 格式，确保端口为数字，如 `mysql://root:pwd@localhost:3306/db` |
| `Unknown database 'user'` | 数据库名称不存在 | 确认数据库名称大小写正确，使用 `SHOW DATABASES` 查看可用数据库 |
| `Failed to generate SQL: Request timed out` | API 请求超时 | 配置 `OPENAI_API_BASE` 指向可达的代理地址 |
| `'str' object has no attribute 'choices'` | 代理返回非标准格式 | 已在 `nl2sql.py` 中兼容多格式响应 |
| `API request failed. Status: 503, model_not_found` | 模型名称不存在于代理网关 | 修改 `OPENAI_MODEL` 为网关支持的模型（如 `Qwen3.6-27B`） |
| `'NoneType' object has no attribute 'strip'` | API 返回空内容 | 已添加空值检查，调用 `strip()` 前判断 None |
| `Expecting value: line 1 column 1 (char 0)` | 响应非 JSON | 已兼容纯文本响应，自动降级处理 |

### 7.2 日志查看

后端使用 Python `logging` 模块记录运行日志，关键日志包括：

- `Trying API URL: {url}` - 尝试调用的 API 端点
- `Response Status: {code}, Content-Type: {type}` - API 响应状态
- `Response Body (first 300 chars): {body}` - 响应体前 300 字符
- `API response type: {type}, keys: {keys}` - 解析后的响应结构
- `Generated SQL: {sql}` - 最终生成的 SQL

通过设置 `LOG_LEVEL=DEBUG` 可查看更详细的调试信息。

### 7.3 排查步骤

1. **前端提示"服务不可用"**: 检查后端服务是否启动（默认端口 8000）
2. **NL2SQL 生成失败**: 查看 [backend/.env](file:///c:/工作资料/cursorTraining/dbEXP/geektime-bootcamp-ai-master/geektime-bootcamp-ai-master/w2/db_query/backend/.env) 配置是否正确，代理地址是否可达
3. **导出按钮无响应**: 打开浏览器开发者工具查看控制台错误
4. **查询结果为空**: 确认 SQL 语法正确，数据库中有数据

---

## 8. 扩展性

- **导出格式扩展**: 可轻松添加新的导出格式（如 Excel、PDF），只需在 `exportUtils.ts` 和后端 API 中新增对应方法
- **后端 API 复用**: 导出接口支持其他系统调用，便于集成到自动化工作流
- **工具函数复用**: 导出逻辑设计为独立函数，便于在不同组件中复用
- **模型适配**: NL2SQL 服务兼容多种 API 响应格式，可灵活切换模型提供商
- **多数据库支持**: 通过 `DatabaseType` 区分 PostgreSQL / MySQL，可扩展支持其他数据库方言
