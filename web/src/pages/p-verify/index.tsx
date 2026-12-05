import React, { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Pill } from '../../design/ui';
import { ApiError, getBundle, verifyBundle } from '../../services/api';
import type { BundlePayload, BundleVerifyResult } from '../../services/api';
import styles from './styles.module.css';

type Tone = 'forged' | 'suspect' | 'clear' | 'muted';

const STATUS_TONE: Record<string, Tone> = {
  VERIFIED: 'clear',
  VERIFIED_WITH_WARNINGS: 'suspect',
  FAILED: 'forged',
};

const STATUS_TEXT: Record<string, string> = {
  VERIFIED: 'VERIFIED · 签名与证据链一致',
  VERIFIED_WITH_WARNINGS: 'VERIFIED_WITH_WARNINGS · 自洽但缺外部信任锚',
  FAILED: 'FAILED · 证据链校验未通过',
};

const FIELD: React.CSSProperties = {
  border: '1px solid var(--dg-line)',
  borderRadius: 'var(--dg-r)',
  background: 'transparent',
  color: 'var(--dg-ink)',
  padding: '10px 12px',
  width: '100%',
};

/** 用浏览器 WebCrypto 算公钥 PEM 的 SHA-256，供与对外公布指纹比对（不把公钥发给服务端）。 */
async function pemFingerprint(pem: string): Promise<string> {
  if (!pem || typeof crypto === 'undefined' || !crypto.subtle) return '';
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(pem));
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('');
}

const BundleVerifyPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [taskId, setTaskId] = useState(searchParams.get('task_id') ?? '');
  const [bundle, setBundle] = useState<BundlePayload | null>(null);
  const [result, setResult] = useState<BundleVerifyResult | null>(null);
  const [fingerprint, setFingerprint] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const original = document.title;
    document.title = '证据包复验 - DeepGuardian';
    return () => { document.title = original; };
  }, []);

  const leaf = useMemo(() => {
    const value = bundle?.leaf;
    return value && typeof value === 'object' ? (value as Record<string, unknown>) : null;
  }, [bundle]);

  const load = async () => {
    const id = taskId.trim();
    if (!id) {
      setError('请填写 task_id（检测任务返回的 task_id）');
      return;
    }
    setBusy(true);
    setError('');
    setResult(null);
    setBundle(null);
    setFingerprint('');
    try {
      const payload = await getBundle(id);
      setBundle(payload);
      const pem = typeof payload.pubkey === 'string' ? payload.pubkey : '';
      setFingerprint(await pemFingerprint(pem));
    } catch (exc) {
      setError(exc instanceof ApiError ? `${exc.code} ${exc.message}` : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const verify = async () => {
    const id = taskId.trim();
    if (!id) {
      setError('请填写 task_id');
      return;
    }
    setBusy(true);
    setError('');
    try {
      setResult(await verifyBundle(id));
    } catch (exc) {
      setError(exc instanceof ApiError ? `${exc.code} ${exc.message}` : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const status = result?.status ?? '';
  const tone = STATUS_TONE[status] ?? 'muted';

  return (
    <PublicShell>
      <div className={styles.wrap}>
        <div className={styles.head}>
          <div className={styles.eyebrow}>EVIDENCE · OFFLINE-FIRST</div>
          <h1 className={styles.title}>证据包复验</h1>
          <p className={styles.lead}>
            输入 task_id 取回自包含证据包，校验 Merkle 路径、报告摘要与检查点签名。
            结果只代表该证据包内部一致；是否可信还取决于公钥是否来自独立公布渠道。
          </p>
        </div>

        <div className={styles.card}>
          <label className={styles.label} htmlFor="task-id">task_id</label>
          <input
            id="task-id"
            className={styles.input}
            style={FIELD}
            value={taskId}
            placeholder="粘贴检测任务返回的 task_id"
            onChange={(event) => setTaskId(event.target.value)}
          />
          <div className={styles.actions}>
            <Btn onClick={load} disabled={busy}>加载证据包</Btn>
            <Btn variant="ghost" onClick={verify} disabled={busy}>在线复验</Btn>
          </div>
          {error ? <div className={styles.error}>{error}</div> : null}
        </div>

        {result ? (
          <div className={styles.card}>
            <div className={styles.row}>
              <Pill tone={tone}>{STATUS_TEXT[status] ?? status}</Pill>
              <span className={styles.mono}>{result.task_id}</span>
            </div>
            {result.reasons.length ? (
              <ul className={styles.reasons}>
                {result.reasons.map((reason) => <li key={reason} className={styles.mono}>{reason}</li>)}
              </ul>
            ) : (
              <p className={styles.small}>无失败原因。</p>
            )}
          </div>
        ) : null}

        {bundle ? (
          <div className={styles.card}>
            <h2 className={styles.h2}>证据包</h2>
            <dl className={styles.facts}>
              <dt>标题</dt><dd className={styles.mono}>{String(bundle.topic ?? bundle.title ?? '—')}</dd>
              <dt>树大小</dt><dd className={styles.mono}>{String(bundle.tree_size ?? '—')}</dd>
              <dt>叶序号</dt><dd className={styles.mono}>{leaf ? String(leaf.seq ?? leaf.index ?? '—') : '—'}</dd>
              <dt>叶哈希</dt><dd className={styles.mono}>{leaf ? String(leaf.leaf_hash ?? '—') : '—'}</dd>
              <dt>公钥 SHA-256</dt>
              <dd className={styles.mono}>{fingerprint || '（浏览器不支持 WebCrypto，未计算）'}</dd>
            </dl>
            <Honesty>
              在线复验由服务端执行，只说明“服务端此刻认为一致”。对外可信要求：离线
              <span className={styles.mono}> dg_verify.py --trusted-key keys/dg_ed25519.pub.pem </span>
              并把上面的公钥指纹与公布值（<span className={styles.mono}>keys/SHA256SUMS</span>）逐字比对。
            </Honesty>
          </div>
        ) : null}

        <p className={styles.small}>
          离线复验说明见 <Link to="/api-doc">API 文档</Link> 与仓库 <span className={styles.mono}>docs/TRUST.md</span>。
        </p>
      </div>
    </PublicShell>
  );
};

export default BundleVerifyPage;