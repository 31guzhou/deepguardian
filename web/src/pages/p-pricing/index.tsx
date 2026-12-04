import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { PublicShell } from '../../components/AppShell';
import PricingHero from '../../widgets/pricing/hero';
import PricingFreeQuota from '../../widgets/pricing/free-quota';
import PricingApiPrice from '../../widgets/pricing/api-price';
import PricingPlans from '../../widgets/pricing/plans';
import PricingSaas from '../../widgets/pricing/saas';
import PricingPrivateDeploy from '../../widgets/pricing/private-deploy';
import PricingClosingCta from '../../widgets/pricing/closing-cta';

export default function PricingPage() {
  const navigate = useNavigate();

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '定价 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const handlePackagePurchase = (packageId: string) => {
    navigate(`/enterprise-consult?package_id=${packageId}`);
  };

  const handleSaasConsult = () => {
    navigate('/enterprise-consult?type=saas_subscription');
  };

  const handlePrivateConsult = () => {
    navigate('/enterprise-consult?type=private_deployment');
  };

  return (
    <PublicShell>
      <PricingHero />
      <PricingFreeQuota />
      <PricingApiPrice />
      <PricingPlans onPurchase={handlePackagePurchase} />
      <PricingSaas onConsult={handleSaasConsult} />
      <PricingPrivateDeploy onConsult={handlePrivateConsult} />
      <PricingClosingCta />
    </PublicShell>
  );
}