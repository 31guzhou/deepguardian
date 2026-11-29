import { useEffect, useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PublicShell } from '../../components/AppShell';
import { Btn, Honesty, Section, SectionHead } from '../../design/ui';

interface FormData {
  companyName: string;
  contactPerson: string;
  contactPhone: string;
  contactEmail: string;
  consultationType: string;
  contentTypes: string[];
  expectedVolume: string;
  specificNeeds: string;
  captchaCode: string;
  userAgreement: boolean;
}

interface FormErrors {
  companyName: boolean;
  contactPerson: boolean;
  contactPhone: boolean;
  contactEmail: boolean;
  consultationType: boolean;
  specificNeeds: boolean;
  captchaCode: boolean;
  userAgreement: boolean;
}

const CONTENT_TYPES = [
  { value: 'image', label: '图片检测' },
  { value: 'audio', label: '音频检测' },
  { value: 'video', label: '视频检测' },
  { value: 'text', label: '文本检测' },
];

const INPUT_BASE = 'w-full bg-white px-3 py-2.5 text-[14px] outline-none';
const LABEL = 'block text-[13px] font-medium';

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

  const fieldStyle = (hasError: boolean) => ({
    borderColor: hasError ? 'var(--dg-forged)' : 'var(--dg-line-2)',
    borderRadius: 2
  });

  const onFileInput = (field: keyof FormData) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    handleInputChange(field, e.target.value);

  return (
    <PublicShell>
      <section className="border-b" style={{ borderColor: 'var(--dg-line)' }}>
        <div className="dg-wrap py-14">
          <p className="dg-label">企业接入 / ENTERPRISE</p>
          <h1 className="dg-display mt-5" style={{ maxWidth: 840, fontSize: 52, lineHeight: 1.1 }}>
            把你的场景写清楚，
            <br />
            <em>我们按边界给方案</em>
          </h1>
          <p className="dg-lede mt-6 max-w-[640px]">
            模态范围、月检测量、是否允许材料出域——这三件事决定了方案是走接口、走套餐还是走私有化。
            表单里写清楚，对接会短很多。
          </p>
          <div className="mt-9 grid gap-6 border-t pt-6 sm:grid-cols-3" style={{ borderColor: 'var(--dg-line-2)' }}>
            {[
              ['24', '小时内响应', '提交后进入商务队列'],
              ['5', '类咨询类型', 'API / 定制 / SaaS / 私有化 / 其他'],
              ['本地', '材料不出域', '私有化部署可选，材料留在内网'],
            ].map(([v, t, d]) => (
              <div key={t} className="flex items-baseline gap-3">
                <span className="dg-num text-[22px] font-semibold leading-none">{v}</span>
                <span className="text-[12.5px] font-medium">{t}</span>
                <span className="dg-small ml-auto hidden text-right sm:block">{d}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <Section>
        <SectionHead
          index="咨询表单"
          title="一张表单，五个字段决定方案"
          lead="带 * 的为必填项：企业名称、联系人、电话、邮箱、咨询类型与需求描述。提交前会做本地校验，校验不通过不会进入提交态。"
        />

        <div className="grid gap-12 lg:grid-cols-[minmax(0,1.28fr)_minmax(0,0.72fr)]">
          <div className="dg-card p-7">
            {showSuccessMessage && (
              <div className="border-l-2 py-3 pl-4" style={{ borderColor: 'var(--dg-clear)', background: 'var(--dg-clear-soft)' }}>
                <div className="dg-num text-[11px]" style={{ color: 'var(--dg-clear)' }}>RECEIVED</div>
                <h3 className="mt-1 text-[15px] font-semibold">提交成功</h3>
                <p className="dg-small mt-1">我们已收到您的咨询需求，将在 24 小时内与您联系。</p>
              </div>
            )}

            {!showSuccessMessage && (
              <form onSubmit={handleSubmit} className="space-y-9">
                {/* 企业信息 */}
                <div>
                  <h3 className="border-b pb-2.5 text-[14.5px] font-semibold" style={{ borderColor: 'var(--dg-line-2)' }}>企业信息</h3>

                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <div>
                      <label htmlFor="company-name" className={LABEL}>
                        企业名称 <span style={{ color: 'var(--dg-ink-3)' }}>*</span>
                      </label>
                      <input
                        type="text"
                        id="company-name"
                        value={formData.companyName}
                        onChange={onFileInput('companyName')}
                        onBlur={(e) => validateField('companyName', e.target.value)}
                        className={INPUT_BASE + ' mt-1.5 border'}
                        style={fieldStyle(formErrors.companyName)}
                        placeholder="请输入企业名称"
                        required
                      />
                      {formErrors.companyName && (
                        <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请输入企业名称</p>
                      )}
                    </div>

                    <div>
                      <label htmlFor="contact-person" className={LABEL}>
                        联系人 <span style={{ color: 'var(--dg-ink-3)' }}>*</span>
                      </label>
                      <input
                        type="text"
                        id="contact-person"
                        value={formData.contactPerson}
                        onChange={onFileInput('contactPerson')}
                        onBlur={(e) => validateField('contactPerson', e.target.value)}
                        className={INPUT_BASE + ' mt-1.5 border'}
                        style={fieldStyle(formErrors.contactPerson)}
                        placeholder="请输入联系人姓名"
                        required
                      />
                      {formErrors.contactPerson && (
                        <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请输入联系人姓名</p>
                      )}
                    </div>

                    <div>
                      <label htmlFor="contact-phone" className={LABEL}>
                        联系电话 <span style={{ color: 'var(--dg-ink-3)' }}>*</span>
                      </label>
                      <input
                        type="tel"
                        id="contact-phone"
                        value={formData.contactPhone}
                        onChange={onFileInput('contactPhone')}
                        onBlur={(e) => validateField('contactPhone', e.target.value)}
                        className={INPUT_BASE + ' mt-1.5 border'}
                        style={fieldStyle(formErrors.contactPhone)}
                        placeholder="手机号或 400 号"
                        required
                      />
                      {formErrors.contactPhone && (
                        <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请输入正确的联系电话</p>
                      )}
                    </div>

                    <div>
                      <label htmlFor="contact-email" className={LABEL}>
                        邮箱 <span style={{ color: 'var(--dg-ink-3)' }}>*</span>
                      </label>
                      <input
                        type="email"
                        id="contact-email"
                        value={formData.contactEmail}
                        onChange={onFileInput('contactEmail')}
                        onBlur={(e) => validateField('contactEmail', e.target.value)}
                        className={INPUT_BASE + ' mt-1.5 border'}
                        style={fieldStyle(formErrors.contactEmail)}
                        placeholder="请输入邮箱地址"
                        required
                      />
                      {formErrors.contactEmail && (
                        <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请输入正确的邮箱地址</p>
                      )}
                    </div>
                  </div>
                </div>

                {/* 咨询需求 */}
                <div>
                  <h3 className="border-b pb-2.5 text-[14.5px] font-semibold" style={{ borderColor: 'var(--dg-line-2)' }}>咨询需求</h3>

                  <div className="mt-4 space-y-5">
                    <div>
                      <label htmlFor="consultation-type" className={LABEL}>
                        咨询类型 <span style={{ color: 'var(--dg-ink-3)' }}>*</span>
                      </label>
                      <select
                        id="consultation-type"
                        value={formData.consultationType}
                        onChange={onFileInput('consultationType')}
                        onBlur={(e) => validateField('consultationType', e.target.value)}
                        className={INPUT_BASE + ' mt-1.5 border'}
                        style={fieldStyle(formErrors.consultationType)}
                        required
                      >
                        <option value="">请选择咨询类型</option>
                        <option value="api-integration">API集成</option>
                        <option value="custom-solution">定制化方案</option>
                        <option value="saas-subscription">SaaS订阅</option>
                        <option value="private-deployment">私有化部署</option>
                        <option value="other">其他</option>
                      </select>
                      {formErrors.consultationType && (
                        <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请选择咨询类型</p>
                      )}
                    </div>

                    <div>
                      <span className={LABEL}>需要检测的内容类型（可多选）</span>
                      <div className="mt-2 grid gap-2 sm:grid-cols-2">
                        {CONTENT_TYPES.map((item) => {
                          const on = formData.contentTypes.includes(item.value);
                          return (
                            <label
                              key={item.value}
                              className="flex cursor-pointer items-center gap-2.5 border px-3 py-2.5 text-[13px]"
                              style={{ borderColor: on ? 'var(--dg-ink)' : 'var(--dg-line-2)', borderRadius: 2 }}
                            >
                              <input
                                type="checkbox"
                                value={item.value}
                                checked={on}
                                onChange={() => handleCheckboxChange(item.value)}
                                className="h-3.5 w-3.5"
                                style={{ accentColor: 'var(--dg-ink)' }}
                              />
                              <span>{item.label}</span>
                            </label>
                          );
                        })}
                      </div>
                    </div>

                    <div>
                      <label htmlFor="expected-volume" className={LABEL}>预计月检测量</label>
                      <select
                        id="expected-volume"
                        value={formData.expectedVolume}
                        onChange={onFileInput('expectedVolume')}
                        className={INPUT_BASE + ' mt-1.5 border'}
                        style={fieldStyle(false)}
                      >
                        <option value="">请选择预计月检测量</option>
                        <option value="less-1k">少于1000次</option>
                        <option value="1k-10k">1000-10000次</option>
                        <option value="10k-100k">10000-100000次</option>
                        <option value="100k-1m">100000-1000000次</option>
                        <option value="more-1m">100万次以上</option>
                      </select>
                    </div>

                    <div>
                      <label htmlFor="specific-needs" className={LABEL}>
                        具体需求描述 <span style={{ color: 'var(--dg-ink-3)' }}>*</span>
                      </label>
                      <textarea
                        id="specific-needs"
                        rows={5}
                        value={formData.specificNeeds}
                        onChange={onFileInput('specificNeeds')}
                        onBlur={(e) => validateField('specificNeeds', e.target.value)}
                        className={INPUT_BASE + ' mt-1.5 resize-none border'}
                        style={fieldStyle(formErrors.specificNeeds)}
                        placeholder="请详细描述您的需求，例如：需要检测的内容类型、预期效果、特殊要求等"
                        required
                      />
                      {formErrors.specificNeeds && (
                        <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请描述您的具体需求</p>
                      )}
                      <p className="dg-small mt-1.5">建议写清模态范围、月量级与是否允许材料出域，给方案会更快。</p>
                    </div>
                  </div>
                </div>

                {/* 校验 */}
                <div>
                  <h3 className="border-b pb-2.5 text-[14.5px] font-semibold" style={{ borderColor: 'var(--dg-line-2)' }}>校验</h3>

                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <div>
                      <label htmlFor="captcha-code" className={LABEL}>
                        验证码 <span style={{ color: 'var(--dg-ink-3)' }}>*</span>
                      </label>
                      <input
                        type="text"
                        id="captcha-code"
                        value={formData.captchaCode}
                        onChange={onFileInput('captchaCode')}
                        onBlur={(e) => validateField('captchaCode', e.target.value)}
                        className={INPUT_BASE + ' mt-1.5 border'}
                        style={fieldStyle(formErrors.captchaCode)}
                        placeholder="请输入验证码"
                        required
                      />
                      {formErrors.captchaCode && (
                        <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请输入验证码</p>
                      )}
                    </div>

                    <div>
                      <span className={LABEL}>验证码图片</span>
                      <div className="mt-1.5 flex items-stretch gap-2">
                        <div
                          onClick={refreshCaptcha}
                          className="dg-num flex h-11 flex-1 cursor-pointer select-none items-center justify-center border text-[16px] tracking-[0.14em]"
                          style={{ borderColor: 'var(--dg-line-2)', background: captchaText === '点击刷新' ? 'var(--dg-surface-2)' : 'var(--dg-surface)', borderRadius: 2, color: captchaText === '点击刷新' ? 'var(--dg-ink-3)' : 'var(--dg-ink)' }}
                          title="点击刷新验证码"
                        >
                          {captchaText}
                        </div>
                        <Btn type="button" variant="ghost" size="sm" onClick={refreshCaptcha}>换一个</Btn>
                      </div>
                    </div>
                  </div>

                  <label className="mt-5 flex cursor-pointer items-start gap-3">
                    <input
                      type="checkbox"
                      checked={formData.userAgreement}
                      onChange={(e) => handleInputChange('userAgreement', e.target.checked)}
                      className="mt-1 h-3.5 w-3.5"
                      style={{ accentColor: 'var(--dg-ink)' }}
                      required
                    />
                    <span className="text-[13px]">
                      我已阅读并同意
                      <a href="#" className="underline underline-offset-2">《用户服务协议》</a>
                      和
                      <a href="#" className="underline underline-offset-2">《隐私政策》</a>
                    </span>
                  </label>
                  {formErrors.userAgreement && (
                    <p className="mt-1.5 text-[12.5px]" style={{ color: 'var(--dg-forged)' }}>校验不通过 · 请同意用户服务协议和隐私政策</p>
                  )}
                </div>

                <div className="border-t pt-6" style={{ borderColor: 'var(--dg-line)' }}>
                  <Btn type="submit" disabled={isSubmitting} className="w-full">
                    {isSubmitting ? '提交中…' : '提交咨询需求'}
                  </Btn>
                  <p className="dg-small mt-2.5">
                    提交后由商务按咨询类型分派；表单只做本地校验，字段内容不会被算法之外的流程读取。
                  </p>
                </div>
              </form>
            )}
          </div>

          <aside>
            <div className="dg-label">提交之后</div>
            <div className="mt-3 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
              {[
                ['进入队列', '按咨询类型分派给对应方向的商务或技术对接人'],
                ['24 小时内回联', '确认模态范围与量级，必要时先约一次材料试用'],
                ['给出方案', '接口 / 套餐 / SaaS / 私有化四条线里选一条，附边界说明'],
              ].map(([k, v]) => (
                <div key={k} className="border-b py-3.5" style={{ borderColor: 'var(--dg-line)' }}>
                  <div className="text-[13.5px] font-medium">{k}</div>
                  <p className="dg-small mt-1">{v}</p>
                </div>
              ))}
            </div>

            <div className="dg-label mt-9">建议提前准备</div>
            <ul className="mt-3 space-y-2.5 text-[13px]">
              {[
                '两到三份可公开的材料样例（脱敏）',
                '月检测量的量级与峰值并发',
                '材料是否允许出域、是否可连外网',
                '要对接的既有系统（审批流 / 工单 / 内容安全平台）',
              ].map((t) => (
                <li key={t} className="flex gap-2.5">
                  <span style={{ color: 'var(--dg-ink-3)' }}>—</span>
                  <span style={{ color: 'var(--dg-ink-2)' }}>{t}</span>
                </li>
              ))}
            </ul>

            <div className="mt-9">
              <Honesty>
                本页表单当前只做前端校验与提交态演示，工单接口与回执尚未接入（未实现 · 501）；“提交成功”不代表已落库。
                正式接入前，请通过页面下方的免费检测与接口文档确认口径。
              </Honesty>
            </div>
          </aside>
        </div>
      </Section>

      <Section tone="surface">
        <SectionHead
          index="其他入口"
          title="不想填表，先自己看"
          lead="三条入口都能直接验证一件事：这套引擎返回的东西，是否匹配你手上的材料。"
        />
        <div className="grid gap-px md:grid-cols-3" style={{ background: 'var(--dg-line)' }}>
          {[
            { t: '免费检测', d: '上传一张图或一段文本，先看判定与证据预览。', to: '/free-detect', b: '立即检测' },
            { t: 'API 文档', d: '五模态接口、返回字段与错误码，集成前先对契约。', to: '/api-doc', b: '看接口' },
            { t: '定价', d: '免费额度、按量单价、套餐与私有化报价口径。', to: '/pricing', b: '看价格' },
          ].map((c) => (
            <div key={c.t} className="p-6" style={{ background: 'var(--dg-surface)' }}>
              <div className="text-[14px] font-medium">{c.t}</div>
              <p className="dg-small mt-2">{c.d}</p>
              <div className="mt-5">
                <Btn to={c.to} variant="ghost" size="sm">{c.b}</Btn>
              </div>
            </div>
          ))}
        </div>
      </Section>

      <section className="dg-desk dg-desk-grid">
        <div className="dg-wrap flex flex-col items-start justify-between gap-8 py-14 md:flex-row md:items-center">
          <div>
            <h2 className="dg-h2" style={{ color: 'var(--dg-desk-text)' }}>司法场景请直接进工作台</h2>
            <p className="dg-body mt-3 max-w-[540px]">
              多文件证据、报告页与异议处理在取证台里；企业侧只需要一个 REST 入口。
            </p>
          </div>
          <div className="flex gap-3">
            <Btn to="/judicial-detect" variant="invert">司法检测</Btn>
            <Btn to="/api-doc" variant="outline-invert">接口契约</Btn>
          </div>
        </div>
      </section>
    </PublicShell>
  );
}
