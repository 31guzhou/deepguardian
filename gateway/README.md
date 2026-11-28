# DG 网关（:8080）

方案 4.1/4.2 的 Express 4 网关。本机离线、无 npm registry，**依赖装不上**，因此交付两套等价实现：

| 入口 | 运行条件 | 状态 |
|---|---|---|
| src/index.js | 自动选择：能 require(express) 用 express_app，否则回落 server | 已跑（回落路径） |
| src/express_app.js | 需要 express/multer/http-proxy-middleware（npm install 后） | 已通过 node --check，**未实跑（待核查）** |
| src/server.js | 零依赖（Node 内置 http），本机验收用 | 已启动并 curl 验证 |

## 启动

    cd D:/DG/gateway
    node src/index.js          # 自动选择（本机走 server.js）
    node src/server.js         # 强制零依赖实现
    npm start                  # 有 node_modules 时同上

环境变量（缺省值见 src/config.js）：

| 变量 | 缺省 | 说明 |
|---|---|---|
| DG_INFERENCE_URL | http://127.0.0.1:8081 | Flask 上游 |
| DG_GATEWAY_PORT | 8080 | 监听端口 |
| DG_GATEWAY_HOST | 127.0.0.1 | 监听地址（局域网演示可 0.0.0.0） |
| DG_INTERNAL_TOKEN | dg-internal-dev-token | 访问 /internal/* 时注入 |
| DG_MAX_CONTENT_LENGTH | 524288000 | 请求体上限（500 MB，现行契约） |
| DG_CORS_ORIGINS | http://localhost:5173,http://127.0.0.1:5173 | CORS 白名单 |
| DG_RATE_PER_MIN / DG_RATE_BURST | 60 / 20 | 每 key 令牌桶 |

## 路由（28 条，src/routes.js 表驱动）

- 现行兼容 5 条：POST /upload、GET /uploads/:file、GET /detect、GET /test、POST /upload_pro（直通 Flask）
- 检测 5 条：/v1/detect/image|batch|video|audio|text|deepfake 全部转 /internal/*（2026-11-29 起 audio/text 不再恒 501）
- 任务/报告/能力/异议/统计/日志/密钥/登录共 12 条
- GET /evidence/:task/:file 证据图代理
- GET /healthz 网关自聚合（存活恒 200）
- GET /readyz 就绪聚合（上游 /readyz；未就绪 503）
- GET /metrics 指标（DG_METRICS_ENABLED=1；直接短路，不进路由表；默认开）

转发规则：白名单头仅透传 Content-Type/Content-Length/X-Api-Key/Authorization/X-Request-Id；
身份头（X-Tenant-Id/X-Api-Key-Id/X-DG-Quota-Consumed）由网关内部派生，客户端自填一律剥离（P0-0）；
/internal 追加 X-Internal-Token；
Flask 不可达 -> 502 {"code":503,"message":"detector_unavailable"}；超时 120s -> 504。
多实例：DG_INSTANCES=N 时每副本令牌桶 = ceil(DG_RATE_PER_MIN/N)，总预算近似不变。

## 与方案 4.2 的差异

1. **Express 依赖离线不可装**：server.js 为零依赖等价实现，路由/限流/代理/错误体共用同一 modules；
   express_app.js 已按 Express 4 + multer + http-proxy-middleware 写好，但未运行（待核查）。
2. **鉴权与配额在 Flask 单点执行**：避免网关与 Flask 双份扣减；网关负责 CORS、体积上限、
   路径穿越拦截与令牌桶，Flask 负责 api_key/JWT 校验与月度配额。方案 4.7 的"网关鉴权"由 Flask 落地。
3. **回调投递在 Python worker**（orchestrator/callback.py），网关不做重试队列；语义一致（HMAC + 1s/10s/60s）。
4. 网关不做上传暂存：body 以 Buffer 原样转发，Flask 落盘；500 MB 上限在两端同时校验。

## 自测（真实输出）

    node --check src/*.js test/*.js          -> 全部通过
    node --test test/                        -> 23 tests / 23 pass / 0 fail（82 ms）
    node src/server.js + curl                -> /healthz 200；Flask 关闭时 /v1/detect/image 502（audio 已实现，缺文件 400）

## 待核查

- 真 Express 4 依赖下的 express_app.js 行为未跑（需联网 npm install）
- 50 文件并发上传、500 MB 大文件转发未压测
- 令牌桶为进程内实现，多实例部署不共享（生产应换 Redis）
