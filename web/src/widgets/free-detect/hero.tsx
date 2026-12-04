/** 免费检测页头部说明（纯展示）。 */
export default function FreeDetectHero() {
  return (
    <div className="dg-noprint border-b" style={{ borderColor: 'var(--dg-line)', background: 'var(--dg-surface)' }}>
      <div className="dg-wrap flex flex-wrap items-end justify-between gap-4 py-8">
        <div>
          <span className="dg-kicker">免费检测 / FREE DETECT</span>
          <h1 className="dg-h2 mt-4">上传一份材料，看它有没有被改过</h1>
          <p className="dg-body mt-2 max-w-[760px]">
            五模态共用一套判定契约：返回结论、置信度、可定位证据与可追溯记录；材料不出域。
          </p>
        </div>
        <span className="dg-num text-[11px]" style={{ color: 'var(--dg-ink-3)' }}>calibrated=false · 单图 10–25s</span>
      </div>
    </div>
  );
}