# CHANGELOG

## 2026-06-30

### fix: 修复 Python 后端与 React 前端 12 项不一致问题 (d028954)

**新增模块**

- 新建 `rag_chat` 模块（`/api/rag-chat`），包含 8 个端点：会话 CRUD、标题/知识库/置顶更新、SSE 流式对话
- 新建 `skill` 模块（`/api/interview/skills`），包含 3 个端点：技能列表、详情、JD 解析

**知识库模块修复**

- 补齐 7 个缺失端点：按 ID 查询、文件下载、按分类过滤、未分类列表、更新分类、关键词搜索、重新向量化
- `/list` 端点新增 `sortBy`（time/size/access/question）和 `vectorStatus` 过滤参数
- `QueryResponse` 新增 `knowledgeBaseId` / `knowledgeBaseName` 字段，前端不再取到 undefined
- 新增 `stream_file()` 异步流式下载支持 S3 文件下载

**日程模块修复**

- 新增 `PATCH /{id}/status` 端点，接受 `?status=` 查询参数，兼容前端 `request.patch()` 调用
- 修复数据丢失：`meetingLink`、`interviewType`、`roundNumber`、`interviewer` 原被合并存入 `location` 列无法读回，现拆分为 4 个独立列
- 所有响应映射补全上述字段

**简历模块修复**

- `UploadResponse` 从 `resume: dict` 改为 `analysis: ResumeAnalysisResponse`，与前端字段名对齐
- `ScoreDetail` 评分范围对齐前端：contentScore 0-25, structureScore 0-20, skillMatchScore 0-25, expressionScore 0-15, projectScore 0-15
- PDF 导出评分分母同步更新

**LLM Provider 修复**

- `VoiceAsrConfig` / `VoiceTtsConfig` 响应字段从 `api_key` 改为 `maskedApiKey`，兼容前端读取，通过 `validation_alias` 保持输入兼容

**语音面试模块修复**

- 新建 `service.py`，封装业务逻辑到 `VoiceInterviewService`
- 修复 6 个桩端点：`create_session` 持久化到 DB，`end`/`pause`/`resume` 实际执行状态变更
- `trigger_evaluation` 返回 `EvaluationStatusResponse`（原返回 `None`）
- `resume_session` 返回 `SessionResponse`（原返回 `None`）

**前端类型修复**

- `voiceInterview.ts`：`sessionId` 类型从 `number` 改为 `string`，匹配 Python 后端 UUID
- 相关 4 个页面（VoiceInterviewPage、EvaluationPage、HistoryPage、HubPage）同步修改
- 移除 `EvaluationPage` 中不再需要的 `parseInt()` 调用

**基础设施修复**

- `database.py`：`get_db` 依赖新增请求成功时 `commit()`、异常时 `rollback()`，修复数据无法持久化的关键 bug
