# DG 证据链信任锚（v2.1 P7-2）

> 目标：复验方不只要"bundle 自洽"，还要知道**这把公钥是谁的**。

## 1. 两种复验强度

| 方式 | 命令 | 结论 |
|---|---|---|
| 自包含 | `python scripts/dg_verify.py bundle.json` | `VERIFIED_WITH_WARNINGS`（`pubkey_out_of_band_missing`）：数据自洽，但公钥来自 bundle 本身 |
| 带信任锚 | `python scripts/dg_verify.py bundle.json --trusted-key keys/dg_ed25519.pub.pem` | `VERIFIED`：签名由**外部发布**的公钥验证，且 bundle 内公钥必须与之一致 |

带 `--trusted-key` 时，bundle 里被替换过的公钥会被判 `bundle_pubkey_mismatch`，即使签名本身能过。

## 2. 发布流程

```bash
python scripts/publish_pubkey.py --out keys/dg_ed25519.pub.pem
# 输出 fingerprint_sha256=...
```

1. 把公钥文件与指纹通过**独立渠道**发布（官网/比赛材料/纸质凭证），不要和 bundle 一起发。
2. 复验方拿到公钥后计算 `sha256sum`，与公布指纹比对。
3. 验证据包：`--trusted-key`。

私钥在 `DG_SIGNING_KEY_PATH` 或 `var/keys/dg_ed25519.pem`，**不进仓库、不进 bundle**。

## 3. 轮换与吊销

- 轮换：新私钥 → 发布新公钥（保留旧公钥一个周期）→ 新检查点用新钥签名。
- 已发出的旧 bundle 用旧公钥复验仍然有效；不要删除旧公钥，直到相关证据包全部过期。
- 私钥泄露：立即停止签名、发布吊销声明、重签新检查点；历史检查点只能标注"密钥已泄露"，
  不能用新钥覆盖（否认证了只追加）。

## 4. 与 bundle 的关系

bundle 的 `pubkey` 字段用于**离线自包含**；`--trusted-key` 用于**把自包含降级为辅助信息**。
两者不一致必须失败，而不是"取其一"。

## 5. 验收

```bash
python -m unittest inference.tests.test_ledger_bundle   # 含 trusted-key 正/反例
python scripts/dg_verify.py var/demo/bundle.json --trusted-key var/keys/dg_ed25519.pub.pem
```