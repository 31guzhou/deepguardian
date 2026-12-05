import type { ApiDetail } from './types';

interface Props {
  apiDetails: ApiDetail[];
  activeApiId: string;
  onSelect: (apiId: string) => void;
}

export default function DocMobileNav({ apiDetails, activeApiId, onSelect }: Props) {
  return (
    <div className="mb-6 flex gap-1.5 overflow-x-auto pb-2 lg:hidden">
      {apiDetails.map((api) => {
        const on = api.id === activeApiId;
        return (
          <button
            key={api.id}
            type="button"
            onClick={() => onSelect(api.id)}
            className="shrink-0 whitespace-nowrap px-3 py-1.5 text-[12px]"
            style={{
              border: '1px solid ' + (on ? 'var(--dg-ink)' : 'var(--dg-line)'),
              borderRadius: 'var(--dg-r)',
              background: on ? 'var(--dg-ink)' : 'transparent',
              color: on ? 'var(--dg-c-fff)' : 'var(--dg-ink-2)',
            }}
          >
            {api.title}
          </button>
        );
      })}
    </div>
  );
}