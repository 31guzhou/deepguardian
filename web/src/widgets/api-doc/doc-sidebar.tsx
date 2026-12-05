import { Btn } from '../../design/ui';
import { cellLine } from './styles';
import type { ApiDetail } from './types';

const NAV_GROUPS: Array<{ label: string; ids: string[] }> = [
  { label: '检测 / DETECT', ids: ['image-detect', 'audio-detect', 'video-detect', 'text-detect', 'deepfake-detect'] },
  { label: '批量与报告', ids: ['batch-detect', 'report-get'] },
  { label: '未实现', ids: ['custom-algorithm'] },
];

interface Props {
  apiDetails: ApiDetail[];
  activeApiId: string;
  onSelect: (apiId: string) => void;
}

export default function DocSidebar({ apiDetails, activeApiId, onSelect }: Props) {
  return (
    <aside className="hidden self-start lg:sticky lg:block" style={{ top: 'calc(var(--dg-nav-h) + 28px)' }}>
      <div className="border-l" style={{ borderColor: 'var(--dg-line)' }}>
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="mb-5">
            <div className="dg-label mb-2 pl-3">{group.label}</div>
            {group.ids.map((id) => {
              const api = apiDetails.find((item) => item.id === id);
              if (!api) return null;
              const on = api.id === activeApiId;
              return (
                <button
                  key={api.id}
                  type="button"
                  aria-current={on ? 'true' : undefined}
                  onClick={() => onSelect(api.id)}
                  className="-ml-px flex w-full items-baseline justify-between gap-2 border-l-2 py-1.5 pl-3 pr-2 text-left text-[12.5px]"
                  style={{
                    borderColor: on ? 'var(--dg-ink)' : 'transparent',
                    color: on ? 'var(--dg-ink)' : 'var(--dg-ink-2)',
                    fontWeight: on ? 600 : 400,
                  }}
                >
                  <span>{api.title}</span>
                  {api.statusBadge ? (
                    <span className="dg-num text-[9.5px]" style={{ color: 'var(--dg-ink-3)' }}>501</span>
                  ) : null}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      <div className="mt-6 border-t pt-4" style={cellLine}>
        <Btn to="/api-manage" variant="ghost" size="sm">签发密钥</Btn>
      </div>
    </aside>
  );
}