import { useEffect } from 'react';
import { PublicShell } from '../../components/AppShell';
import AboutHero from '../../widgets/about-us/hero';
import AboutStatStrip from '../../widgets/about-us/stat-strip';
import AboutWhatWeDo from '../../widgets/about-us/what-we-do';
import AboutMetrics from '../../widgets/about-us/metrics';
import AboutRoles from '../../widgets/about-us/roles';
import AboutMilestones from '../../widgets/about-us/milestones';
import AboutCooperation from '../../widgets/about-us/cooperation';
import AboutContact from '../../widgets/about-us/contact';
import AboutClosingCta from '../../widgets/about-us/closing-cta';

export default function AboutUsPage() {
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '关于我们 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  return (
    <PublicShell>
      <AboutHero />
      <AboutStatStrip />
      <AboutWhatWeDo />
      <AboutMetrics />
      <AboutRoles />
      <AboutMilestones />
      <AboutCooperation />
      <AboutContact />
      <AboutClosingCta />
    </PublicShell>
  );
}