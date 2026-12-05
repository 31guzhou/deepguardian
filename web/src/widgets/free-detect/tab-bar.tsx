import * as Tabs from '@radix-ui/react-tabs';
import type { TabType } from './types';

const TABS: Array<{ id: TabType; label: string }> = [
  { id: 'image', label: '图片检测' },
  { id: 'deepfake', label: '深度伪造' },
  { id: 'audio', label: '音频检测' },
  { id: 'video', label: '视频检测' },
  { id: 'text', label: '文本检测' },
  { id: 'custom-algorithm', label: '自定义算法' },
];

interface TabBarProps {
  activeTab: TabType;
  onTabChange: (tab: TabType) => void;
}

/** 内容类型选择标签页（W6：Radix Tabs 原语，键盘/aria 由原语负责）。 */
export default function FreeDetectTabBar({ activeTab, onTabChange }: TabBarProps) {
  return (
    <div className="mb-8">
      <Tabs.Root value={activeTab} onValueChange={(value) => onTabChange(value as TabType)}>
        <Tabs.List className="flex flex-wrap gap-1 border-b" style={{ borderColor: 'var(--dg-line)' }}>
          {TABS.map((tab) => {
            const on = activeTab === tab.id;
            return (
              <Tabs.Trigger
                key={tab.id}
                value={tab.id}
                // 面板由页面条件渲染、不在 Tabs.Root 内，Radix 生成的 aria-controls 指向不存在的元素。
                aria-controls={undefined}
                className="-mb-px border-b-2 px-4 py-2.5 text-[13px] transition-colors"
                style={{
                  borderColor: on ? 'var(--dg-ink)' : 'transparent',
                  color: on ? 'var(--dg-ink)' : 'var(--dg-ink-3)',
                  fontWeight: on ? 600 : 400,
                }}
              >
                {tab.label}
              </Tabs.Trigger>
            );
          })}
        </Tabs.List>
      </Tabs.Root>
    </div>
  );
}