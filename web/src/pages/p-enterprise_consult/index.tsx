import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PublicShell } from '../../components/AppShell';
import { Section, SectionHead } from '../../design/ui';
import EnterpriseConsultHero from '../../widgets/ent-consult/hero';
import EnterpriseConsultForm from '../../widgets/ent-consult/form';
import EnterpriseConsultAside from '../../widgets/ent-consult/aside';
import EnterpriseConsultOtherEntries from '../../widgets/ent-consult/other-entries';
import type { FormData, FormErrors } from '../../widgets/ent-consult/types';

export default function EnterpriseConsultPage() {
  const [searchParams] = useSearchParams();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showSuccessMessage, setShowSuccessMessage] = useState(false);
  const [captchaText, setCaptchaText] = useState('点击刷新');

  const [formData, setFormData] = useState<FormData>({
    companyName: '',
    contactPerson: '',
    contactPhone: '',
    contactEmail: '',
    consultationType: '',
    contentTypes: [],
    expectedVolume: '',
    specificNeeds: '',
    captchaCode: '',
    userAgreement: false
  });

  const [formErrors, setFormErrors] = useState<FormErrors>({
    companyName: false,
    contactPerson: false,
    contactPhone: false,
    contactEmail: false,
    consultationType: false,
    specificNeeds: false,
    captchaCode: false,
    userAgreement: false
  });

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '企业方案咨询 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 处理URL参数并预填表单
  useEffect(() => {
    const packageId = searchParams.get('package_id');
    const type = searchParams.get('type');

    if (packageId) {
      const typeMapping: Record<string, string> = {
        'basic': 'saas-subscription',
        'standard': 'saas-subscription',
        'premium': 'saas-subscription'
      };
      if (typeMapping[packageId]) {
        setFormData(prev => ({ ...prev, consultationType: typeMapping[packageId] }));
      }
    }

    if (type === 'private_deployment') {
      setFormData(prev => ({ ...prev, consultationType: 'private-deployment' }));
    }
  }, [searchParams]);

  // 验证器函数
  const validators = {
    required: (value: string) => value.trim() !== '',
    email: (value: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value),
    phone: (value: string) => /^1[3-9]\d{9}$/.test(value) || /^400-\d{3}-\d{4}$/.test(value)
  };

  // 验证字段
  const validateField = (fieldName: keyof FormData, value: string | boolean): boolean => {
    let isValid = false;

    switch (fieldName) {
      case 'companyName':
        isValid = validators.required(value as string);
        break;
      case 'contactPerson':
        isValid = validators.required(value as string);
        break;
      case 'contactPhone':
        isValid = validators.phone(value as string);
        break;
      case 'contactEmail':
        isValid = validators.email(value as string);
        break;
      case 'consultationType':
        isValid = validators.required(value as string);
        break;
      case 'specificNeeds':
        isValid = validators.required(value as string);
        break;
      case 'captchaCode':
        isValid = validators.required(value as string);
        break;
      case 'userAgreement':
        isValid = value as boolean;
        break;
    }

    setFormErrors(prev => ({ ...prev, [fieldName]: !isValid }));
    return isValid;
  };

  // 处理输入变化
  const handleInputChange = (fieldName: keyof FormData, value: string | boolean) => {
    setFormData(prev => ({ ...prev, [fieldName]: value }));

    // 实时验证（如果之前有错误）
    if ((formErrors as unknown as Record<string, boolean>)[fieldName as string]) {
      validateField(fieldName, value);
    }
  };

  // 处理复选框变化
  const handleCheckboxChange = (value: string) => {
    setFormData(prev => {
      const newContentTypes = prev.contentTypes.includes(value)
        ? prev.contentTypes.filter(type => type !== value)
        : [...prev.contentTypes, value];
      return { ...prev, contentTypes: newContentTypes };
    });
  };

  // 刷新验证码
  const refreshCaptcha = () => {
    const buf = new Uint32Array(1);
    crypto.getRandomValues(buf);
    const randomText = buf[0].toString(36).slice(-6).toUpperCase();
    setCaptchaText(randomText);
  };

  // 处理表单提交
  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();

    // 验证所有字段
    const fieldsToValidate: (keyof FormData)[] = [
      'companyName',
      'contactPerson',
      'contactPhone',
      'contactEmail',
      'consultationType',
      'specificNeeds',
      'captchaCode'
    ];

    let isFormValid = true;

    fieldsToValidate.forEach(field => {
      if (!validateField(field, formData[field] as string | boolean)) {
        isFormValid = false;
      }
    });

    // 验证用户协议
    if (!validateField('userAgreement', formData.userAgreement)) {
      isFormValid = false;
    }

    if (isFormValid) {
      setIsSubmitting(true);

      // 模拟提交
      setTimeout(() => {
        setIsSubmitting(false);
        setShowSuccessMessage(true);
      }, 2000);
    }
  };

  return (
    <PublicShell>
      <EnterpriseConsultHero />

      <Section>
        <SectionHead
          index="咨询表单"
          title="一张表单，五个字段决定方案"
          lead="带 * 的为必填项：企业名称、联系人、电话、邮箱、咨询类型与需求描述。提交前会做本地校验，校验不通过不会进入提交态。"
        />

        <div className="grid gap-12 lg:grid-cols-[minmax(0,1.28fr)_minmax(0,0.72fr)]">
          <EnterpriseConsultForm
            formData={formData}
            formErrors={formErrors}
            isSubmitting={isSubmitting}
            showSuccessMessage={showSuccessMessage}
            captchaText={captchaText}
            onFieldChange={handleInputChange}
            onCheckboxChange={handleCheckboxChange}
            onValidateField={validateField}
            onRefreshCaptcha={refreshCaptcha}
            onSubmit={handleSubmit}
          />
          <EnterpriseConsultAside />
        </div>
      </Section>

      <EnterpriseConsultOtherEntries />
    </PublicShell>
  );
}