/**
 * 内联图标（替代整包 Font Awesome）：全站只用到 10 个图标，
 * 引整包会随构建产出 ~1.1 MB 字体文件。线宽/视角统一 24×24。
 */
import type { ReactElement } from 'react';

export type IconName =
  | 'check'
  | 'alert-circle'
  | 'alert-triangle'
  | 'minus'
  | 'image'
  | 'user-shield'
  | 'microphone'
  | 'video'
  | 'text'
  | 'file';

const PATHS: Record<IconName, ReactElement> = {
  check: <polyline points="4,12.5 9.5,18 20,6" />,
  'alert-circle': <><circle cx="12" cy="12" r="9" /><line x1="12" y1="7.5" x2="12" y2="13" /><circle cx="12" cy="16.5" r="1" fill="currentColor" stroke="none" /></>,
  'alert-triangle': <><path d="M12 3.5 21 20H3z" /><line x1="12" y1="9" x2="12" y2="14" /><circle cx="12" cy="17" r="1" fill="currentColor" stroke="none" /></>,
  minus: <line x1="5" y1="12" x2="19" y2="12" />,
  image: <><rect x="3.5" y="4.5" width="17" height="15" rx="2" /><circle cx="9" cy="10" r="1.8" /><path d="M4.5 17.5 10 12.5l3 2.5 3.5-3.5 3 3" /></>,
  'user-shield': <><circle cx="9" cy="8" r="3.2" /><path d="M3.5 19c.6-3.4 2.8-5.2 5.5-5.2 1.2 0 2.3.3 3.2.9" /><path d="M16.5 11.5 21 13v3.2c0 2.3-1.8 3.8-4.5 4.8-2.7-1-4.5-2.5-4.5-4.8V13z" /></>,
  microphone: <><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0" /><line x1="12" y1="18" x2="12" y2="21" /></>,
  video: <><rect x="3" y="6" width="12" height="12" rx="2" /><path d="M15 11l6-3v8l-6-3z" /></>,
  text: <><path d="M5 5h14v14H5z" /><line x1="8" y1="9" x2="16" y2="9" /><line x1="8" y1="12.5" x2="16" y2="12.5" /><line x1="8" y1="16" x2="13" y2="16" /></>,
  file: <><path d="M6 3h8l4 4v14H6z" /><path d="M14 3v4h4" /></>,
};

export function Icon({ name, className }: { name: IconName; className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="1em"
      height="1em"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name]}
    </svg>
  );
}