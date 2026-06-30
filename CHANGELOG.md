# CHANGELOG

## 2026-06-30

### fix: 修复 LM Studio 等本地 OpenAI 兼容服务连通性测试报 Unexpected endpoint or method

**现象**：`POST /api/llm-provider/{name}/test` 对 LM Studio provider 始终返回 `{success: false}`，日志报 `Unexpected endpoint or method. (POST /chat/completions)`。LM Studio 端日志显示它确实收到了请求，但路径是 `/chat/completions`，而非其期望的 `/v1/chat/completions`，故返回 200 但带错误体。

**根因**：provider 的 `base_url` 配的是 `http://192.168.100.110:1234`（只有 host:port，无路径）。LangChain `ChatOpenAI` / `OpenAIEmbeddings` 会把 `/chat/completions`、`/embeddings` 直接拼到 base_url 后面，得到 `http://192.168.100.110:1234/chat/completions`，缺少 `/v1` 前缀。LM Studio / vLLM / Ollama 等 OpenAI 兼容服务的端点固定为 `/v1/chat/completions`，路径不匹配即报错。

**修复**：`app/ai/provider_registry.py` 新增 `_normalize_base_url()`，在 `register_chat_client` / `register_embedding_model` 注册时规范化 base_url：
- URL 无路径（只有 host:port）时自动补 `/v1`；
- URL 已有路径（如 `/api/v1`、`/coding`）保持原样，避免破坏自定义路径。

**验证**：
- 新增 `tests/test_llm_provider/test_normalize_base_url.py`，覆盖根路径、带尾斜杠、已有 `/v1`、自定义路径、空串 5 种形态，断言全部通过。
- 全量 `pytest tests/` 15 项通过。
- 容器 live reload 后调用 `POST /api/llm-provider/embed/test`，返回 `{"success": true, "message": "连接成功"}`，LM Studio 端日志显示请求路径变为 `/v1/chat/completions`。

### fix: 修复 /api/llm-provider/{name}/test 始终返回连接失败（registry key 与 API 标识不一致）

**现象**：前端调用 `POST /api/llm-provider/embed/test`（路径里的 `embed` 是 provider 名）始终返回 `{success: false, message: "连接失败，请检查配置"}`，即使该 provider 配置正确、其他 LLM 调用正常。

**根因**：`_register_to_registry` 用 `str(entity.id)`（数字主键，如 `"1"`）作为 `LlmProviderRegistry` 的 key，但 API 层（`test_provider` / `delete_provider`）全部以 `entity.name`（如 `"embed"`）作为标识查找。`test_provider` 流程：
1. `find_by_name(session, "embed")` 命中 entity；
2. `"embed" not in get_all_chat_providers()`（registry 里只有 `"1"`）→ 触发再次注册，仍注册成 `"1"`；
3. `test_connectivity("embed")` 在 `_chat_clients` 里找不到 `"embed"` → 直接返回 `False`，根本没发起任何 LLM 调用。

**修复**：`app/modules/llm_provider/service.py` 的 `_register_to_registry` 改用 `entity.name` 作为 `register_chat_client` / `register_embedding_model` 的 `provider_id`，与 API 层标识保持一致。`delete_provider` 里 `remove_chat_client(str(provider_id))` 也随之正确（`provider_id` 本就是 name）。

**验证**：
- 新增 `tests/test_llm_provider/test_registry_key.py`：mock `ChatOpenAI` / `OpenAIEmbeddings` / `decrypt_api_key`，断言注册后 key 为 `entity.name` 而非 `str(entity.id)`，且 `test_connectivity(entity.name)` 能命中并调用 `client.invoke`。修复前 2 个断言失败，修复后通过。
- 容器内重跑 `pytest tests/` 全部 10 项通过。
- 在运行中的 dev 容器调用 `POST /api/llm-provider/embed/test`，日志从静默返回 False 变为 `Provider embed connectivity test failed: Unexpected endpoint or method. (POST /chat/completions)` —— 证明 registry 命中、实际发起了 LLM 调用，剩余失败属 provider 自身端点不兼容，与本次 bug 无关。

### fix: 修复进程重启后 LLM Provider 未注册导致所有 AI 接口报 No chat client registered

**根因**：`LlmProviderRegistry` 是纯内存结构，仅在通过 API 增删改 provider 时同步。`main.py` 的 `lifespan` 启动时只调用了 `settings.initialize()` 预热 Redis，未从 DB 加载已存在的 provider 到 registry。进程重启后 registry 为空，所有走 `StructuredOutputInvoker` / `get_chat_client_or_default` 的 LLM 调用（简历分析、JD 解析、面试题生成、评估、RAG 查询、向量化等）一律抛 `No chat client registered`。

**修复**：
- `app/modules/llm_provider/service.py` 新增 `register_all_on_startup()`：从 DB 加载所有 `is_active=True` 的 provider，按 `is_default DESC, is_default_embedding DESC, id ASC` 顺序注册到 registry，确保默认 provider 成为 `_default_chat_client`；单个 provider 注册失败不阻塞其余。
- `app/main.py` 的 `lifespan` 在 `settings.initialize()` 后调用 `register_all_on_startup()`，异常被捕获并记录但不阻塞应用启动。

**验证**：
- 手动调用 `register_all_on_startup()` 确认注册了 2 个 active provider（id=9/11），`_default_chat_client` 已设置。
- 重启容器后调用 JD 解析接口，错误从 `No chat client registered` 变为 `'str' object has no attribute 'choices'`（provider URL 返回非标准响应的独立问题），证明 registry 已填充、LLM client 已被实际调用。

**遗留**：`https://hyka.com.cn/coding` 这个 provider 返回非标准响应（`'str' object has no attribute 'choices'`），属 provider 配置/兼容性问题，与 registry 注册逻辑无关；`test_provider` 端点存在 name vs id 键不匹配的预存 bug，亦不在本次范围。

### fix: 修复后端 session/知识库/简历三类运行时错误

**问题1：session 相关接口 500（列不存在）**

- 根因：`InterviewSessionEntity` 模型定义了 `evaluate_error`、`category_scores_json` 两列，但初始迁移 `a3db933c71f5` 建表时漏建，导致查询 `interview_sessions` 时报 `column interview_sessions.evaluate_error does not exist`
- 修复：新增迁移 `b1f4e2a8c9d0_add_session_evaluate_columns`，补齐两列（`Text, nullable=True`），已在容器内执行 `alembic upgrade head`

**问题2：知识库二次上传必失败（唯一约束冲突）**

- 根因：`KnowledgeBaseService.upload` 把 `file_hash` 硬编码为 `"pending"`，所有文件 hash 相同，第二次上传触发 `ix_knowledge_bases_file_hash` 唯一约束冲突
- 修复：改用 `calculate_file_hash(content)` 计算真实 hash；新增 `find_by_hash` 查重，命中时返回 `duplicate=True` + `message="检测到相同文件，已返回历史记录"`，与 resume 模块行为一致；`UploadKnowledgeBaseResponse` 新增 `message` 字段

**问题3：简历后台分析报连接并发/嵌套事务错误**

- 根因：`ResumeService._run_analysis` 通过 `asyncio.create_task` 启动后台任务，却复用请求作用域的 `AsyncSession`；请求结束后 session 被关闭/连接归还连接池，后台任务仍在使用，触发 `cannot perform operation: another operation is in progress` 与 `cannot use Connection.transaction() in a manually started transaction`
- 修复：`_run_analysis` 不再接收请求 session，内部用 `async with AsyncSessionLocal() as session` 自建独立 session，并在成功/失败路径各自 `commit()`

**遗留**

- 简历后台分析现已能进入 LangGraph 执行，但暴露出新问题：`Checkpointer requires one or more of the following 'configurable' keys: thread_id, checkpoint_ns, checkpoint_id`，属 LangGraph checkpointer 配置问题，不在本次修复范围

### fix: 修复 LangGraph checkpointer 配置导致所有 graph 调用崩溃

**根因**：7 个 LangGraph 工作流（resume / knowledgebase×2 / interview×2 / voice_interview / schedule）编译时均挂载了 `MemorySaver` checkpointer，但所有调用方 `ainvoke()` 都未传 `config={"configurable": {"thread_id": ...}}`，触发 `Checkpointer requires ... thread_id` 错误。更本质的是：每个 graph 都是每次请求新建的，`MemorySaver` 也随之每次新建，根本无法跨请求恢复状态，纯属装饰却让所有调用崩溃。

**修复**：移除全部 7 个 graph 的 `MemorySaver` checkpointer 及其 import，`builder.compile()` 不再传 `checkpointer`。重试逻辑通过 `add_conditional_edges` 在单次调用内完成，状态持久化由 service 层负责，checkpointer 无实际价值。

**涉及文件**：
- `app/modules/resume/graphs/analysis_graph.py`
- `app/modules/knowledgebase/graphs/rag_query_graph.py`
- `app/modules/knowledgebase/graphs/vectorization_graph.py`
- `app/modules/interview/graphs/question_gen_graph.py`
- `app/modules/interview/graphs/evaluation_graph.py`
- `app/modules/voice_interview/graphs/evaluation_graph.py`
- `app/modules/schedule/graphs/invitation_parse_graph.py`

**验证**：简历上传后后台分析正常进入 LangGraph，重试逻辑（retry 1→2→3）按设计工作，日志无 checkpointer 错误。

**遗留**：简历分析现暴露 `No chat client registered`（LLM provider 未注册），属 LLM 配置问题，与 checkpointer 无关。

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
