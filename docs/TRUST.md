# DG 证据链信任锚（v2.1 P7-2）

> 目标：复验方不只要"bundle 自洽"，还要知道**这把公钥是谁的**。

## 1. 两种复验强度

| 方式 | 命令 | 结论 |
|---|---|---|
| 自包含 | `python scripts/dg_verify.py bundle.json` | `VERIFIED_WITH_WARNINGS`（`pubkey_out_of_band_missing`）：数据自洽，但公钥来自 bundle 本身 |
| 带信任锚 | `python scripts/dg_verify.py bundle.json --trusted-key keys/dg_ed25519.pub.pem` | `VERIFIED`：签名由**外部发布**的公钥验证，且 bundle 内公钥必须与之一致 |

带 `--trusted-key` 时，bundle 里被替换过的公钥会被判 `bundle_pubkey_mismatch`，即使签名本身能过。

## 2. 发布流程

本仓已经放了**可对外发布的信任锚**（公钥是公开信息，私钥不在仓库）：

| 文件 | 内容 |
|---|---|
| [keys/dg_ed25519.pub.pem](../keys/dg_ed25519.pub.pem) | Ed25519 公钥（PEM） |
| [keys/SHA256SUMS](../keys/SHA256SUMS) | 公钥文件 SHA-256（发布指纹 `4c29a1c14d1ecec6af834913ae4cbc22b72c841ddffea406ce6a613c4e3c1a9a`） |

```bash
python scripts/publish_pubkey.py --out keys/dg_ed25519.pub.pem   # 重新导出（内容不变）
sha256sum keys/dg_ed25519.pub.pem                               # 应等于 keys/SHA256SUMS
```

1. 把公钥文件与指纹通过**独立渠道**发布（官网/比赛材料/纸质凭证），不要和 bundle 一起发。
   本仓的 `keys/` 目录是最低成本的发布位（复验方可直接取用 + 比对下载内容的 sha256）。
2. 复验方拿到公钥后计算 `sha256sum`，与公布指纹（`keys/SHA256SUMS` 或比赛材料）比对。
3. 验证据包：`--trusted-key`。

私钥在 `DG_SIGNING_KEY_PATH` 或 `var/keys/dg_ed25519.pem`，**不进仓库、不进 bundle**。

> 边界：本仓只能保证"公钥+指纹从哪里取"；真正的**对外渠道**（官网/证书/赛方材料）仍需有人发一次。
> 在该动作完成前，只能说"信任锚已就绪、可被独立获取"，不能说"已对外公布"。

## 3. 轮换与吊销

- 轮换：新私钥 → 发布新公钥（保留旧公钥一个周期）→ 新检查点用新钥签名。
- 已发出的旧 bundle 用旧公钥复验仍然有效；不要删除旧公钥，直到相关证据包全部过期。
- 私钥泄露：立即停止签名、发布吊销声明、重签新检查点；历史检查点只能标注"密钥已泄露"，
  不能用新钥覆盖（否认证了只追加）。

## 4. 与 bundle 的关系

bundle 的 `pubkey` 字段用于**离线自包含**；`--trusted-key` 用于**把自包含降级为辅助信息**。
两者不一致必须失败，而不是"取其一"。

## 5. 轮换与多公钥（v2.3）

- `keys/index.json`（首次轮换后生成）：`active` + `retired` 公钥索引，只含公钥，可提交；
  bundle 的 `pubkeys` 字段带全部公钥，复验方逐个试——旧检查点/旧 bundle 在轮换后仍可验。
- 轮换命令：`python scripts/rotate_key.py --dry-run` 先看，再正式执行；旧私钥保留在 `var/keys/`，
  `SHA256SUMS` 追加新指纹，**新指纹要重新发到外部渠道**。
- 显式 `--trusted-key` 仍只认指定那一把：bundle 自带的旧钥不稀释信任锚。
- 边界：无私钥托管/KMS/HSM；私钥仍在本机 `var/keys/`。

## 6. 验收

```bash
python -m unittest inference.tests.test_ledger_bundle   # 含 trusted-key 正/反例
python -m unittest inference.tests.test_rotate_key      # 轮换/多公钥
python scripts/check_ledger.py                           # 根/签名/分层快照审计
python scripts/dg_verify.py var/demo/bundle.json --trusted-key keys/dg_ed25519.pub.pem
sha256sum keys/dg_ed25519.pub.pem                        # 与 keys/SHA256SUMS 一致
```