import { Btn } from '../../design/ui';
import type { Scene } from './scenes';

interface SceneDetailProps {
  scene: Scene;
}

export default function SolutionSceneDetail({ scene }: SceneDetailProps) {
  return (
    <div className="mt-10 grid gap-14 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
      <div>
        <div className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>{scene.tag}</div>
        <h2 className="dg-h2 mt-3 text-[30px]">{scene.claim}</h2>
        <p className="dg-body mt-4 max-w-[560px]">{scene.lead}</p>

        <div className="mt-8">
          {scene.points.map((p) => (
            <div key={p.t} className="border-t py-4" style={{ borderColor: 'var(--dg-line)' }}>
              <div className="text-[14px] font-medium">{p.t}</div>
              <p className="dg-small mt-1.5 max-w-[560px]">{p.d}</p>
            </div>
          ))}
        </div>

        <div className="mt-8 flex flex-wrap gap-3">
          {scene.cta.map((c, i) => (
            <Btn key={c.to} to={c.to} variant={i === 0 ? 'primary' : 'ghost'}>
              {c.text}
            </Btn>
          ))}
        </div>
      </div>

      <div>
        <div className="dg-label">这类材料</div>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {scene.materials.map((m) => (
            <span key={m} className="dg-pill dg-pill--muted">{m}</span>
          ))}
        </div>

        <div className="dg-label mt-10">结论落到哪儿</div>
        <div className="mt-2 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
          {scene.accept.map((a) => (
            <div key={a.who} className="border-b py-3" style={{ borderColor: 'var(--dg-line)' }}>
              <div className="flex items-baseline justify-between gap-4">
                <span className="text-[13.5px] font-medium">{a.who}</span>
                <span className="text-[13px]" style={{ color: 'var(--dg-ink-2)' }}>{a.see}</span>
              </div>
              <div className="dg-small mt-1">依据 · {a.why}</div>
            </div>
          ))}
        </div>
        <p className="dg-small mt-4">
          结论三态由接口返回，页面不二次判定；复核人签字仍是最后一环。
        </p>
      </div>
    </div>
  );
}