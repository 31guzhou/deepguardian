# DG 部署与启动顺序

## 1. 端口与进程

| 进程 | 端口 | 启动命令（DG 根目录） | 说明 |
|---|---|---|---|
| MySQL 8.0 | 3306 | D:/DG/deploy/docker-compose.yml 或本机安装 | 7 张表 |
| Redis 7 | 6379 | 同上 | 队列/配额/缓存/GPU 锁 |
| MinIO | 9000 / 9001 | 同上 | 两桶 dg-upload / dg-evidence |
| Flask 推理 | 8081 | python -m inference.app | 仅内网 |
| worker | — | python -m inference.worker | 批任务消费，concurrency=1 |
| Express 网关 | 8080 | cd D:/DG/gateway && node src/index.js | 对外唯一入口 |
| 前端 | 5173 | 在现有 app 仓库 npm run dev | VITE_API_BASE_URL=http://127.0.0.1:8080 |

启动顺序：MySQL/Redis/MinIO → Flask(8081) → worker → 网关(8080) → 前端(5173)。
网关在 Flask 未就绪时会返回 502/503，属正常。

## 2. Python 环境

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r D:/DG/inference/requirements.txt

只跑接口联调（无 GPU/无 torch/无 cv2）时，可不装 torch/opencv，用 stub：

    set DG_DEEP_BACKEND=stub
    set DG_TRAD_BACKEND=stub
    set DG_ALLOW_STUB=true
    set DG_TRAD_ALLOW_STUB=true

此时结果会明确标注 backend=stub 与"待核查"，不得当作真实推理指标。

## 3. 数据库初始化

    python D:/DG/scripts/init_db.py --create-db

脚本会打印待执行语句数；未安装 pymysql 或 MySQL 未启动时输出"[待核查]"并非失败退出（代码与 SQL 已交付）。
容器方式：docker compose -f D:/DG/deploy/docker-compose.yml up -d 会自动挂载 schema.sql。

## 4. 现行资产（不复制、不修改）

DG 通过只读桥接使用 D:\all\2-DG\ImageTampering\ImageTampering：

- app.py / infer.py：/upload 的语义来源（本仓库不 import Flask app，仅复用 infer.inference）
- models/mvssnet.py、models/resfcn.py、common/tools.py、common/transforms.py、common/utils.py
- pre_model/ 四个权重共 1.57 GB（casia 两份 786 MB）
- data_example/ 4 组 jpg + gt.png

路径由 D:/DG/config/config.yaml 的 app.legacy_root 指定，可用 DG_LEGACY_ROOT 覆盖。
离线/内网部署必须预置 TORCH_HOME（MVSS 的 constrain 分支与 ResFCN 的 pretrained 分支都会触发
ResNet50 ImageNet 权重下载）。

## 5. 环境变量

见 D:/DG/.env.example。优先级：环境变量 > config.yaml。
关键项：DG_LEGACY_ROOT、DG_INTERNAL_TOKEN、DG_DEVICE、DG_STORE_DRIVER、DG_MYSQL_*、DG_REDIS_*、DG_MINIO_*。

## 6. 启动后自检

    curl http://127.0.0.1:8081/test                     # {"message": "后端运行正常"}
    curl http://127.0.0.1:8081/healthz                  # 通道/存储/资产状态
    curl http://127.0.0.1:8080/healthz                  # 网关聚合
    curl -X POST http://127.0.0.1:8081/upload_pro -F "file=@a.jpg" -F "scene=free"
    curl -X POST http://127.0.0.1:8080/v1/detect/image -H "X-Api-Key: <key>" -F "file=@a.jpg"

默认开发密钥见 config.yaml api.default_key（仅开发；生产必须重建）。

## 7. 已知限制（待核查）

- 本机无 torch/CUDA：真实双模型推理、GPU 8 GB 串行化、P50/P95 未实测。
- 本机已装 cv2 5.1.0：SIFT/G2NN/谱聚类/RANSAC/ZNCC 在 4 组 GT 上真实跑通（参数未标定，仅基线）。
- 本机无 torch：深度双模型前向、预热、显存串行、真实 model_ver 未实测。
- 本机无 MySQL/Redis/MinIO：存储层以 MemoryRepo/NoopCache 兜底跑通，真实持久化未验证。
- PDF 导出未启用（X-16），返回 501。
- 视频/音频/文本/深度伪造为基线实现（阈值未标定）；接口调用已落库（task/report/存证链 3 步），见 docs/MULTIMODAL.md。
- 音频仅支持 WAV PCM（无 ffmpeg）；mp3/aac 需先转码。
- 证据图签名访问默认开发态公开（app.public_evidence=1）；生产置 0。
