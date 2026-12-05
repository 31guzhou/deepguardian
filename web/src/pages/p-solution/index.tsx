import { useEffect, useState } from 'react';
import { PublicShell } from '../../components/AppShell';
import { Section, SectionHead } from '../../design/ui';
import SolutionHero from '../../widgets/solution/hero';
import SolutionStats from '../../widgets/solution/stats';
import SolutionSceneDetail from '../../widgets/solution/scene-detail';
import SolutionDeliverables from '../../widgets/solution/deliverables';
import SolutionAccess from '../../widgets/solution/access';
import SolutionDeskCta from '../../widgets/solution/desk-cta';
import { SCENES } from '../../widgets/solution/scenes';

export default function SolutionPage() {
  const [activeSolutionCategory, setActiveSolutionCategory] = useState('judicial');

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '解决方案 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const scene = SCENES.find((s) => s.id === activeSolutionCategory) ?? SCENES[0];

  return (
    <PublicShell>
      <SolutionHero />
      <SolutionStats />
      <Section>
        <SectionHead
          index="场景分类"
          title="选一个场景，看它落在谁的桌面上"
          lead="四个场景共用一套取证与仲裁；差别在于材料类型、结论去向和复核人的动作。"
        />
        <div className="flex flex-wrap gap-x-9 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
          {SCENES.map((s) => {
            const on = s.id === activeSolutionCategory;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setActiveSolutionCategory(s.id)}
                className="relative -mt-px py-3.5 text-[14px]"
                style={{ color: on ? 'var(--dg-ink)' : 'var(--dg-ink-3)', fontWeight: on ? 600 : 400 }}
              >
                {s.label}
                {on ? <span className="absolute left-0 right-0 top-0 h-[2px]" style={{ background: 'var(--dg-ink)' }} /> : null}
              </button>
            );
          })}
        </div>
        <SolutionSceneDetail scene={scene} />
      </Section>
      <SolutionDeliverables />
      <SolutionAccess />
      <SolutionDeskCta />
    </PublicShell>
  );
}