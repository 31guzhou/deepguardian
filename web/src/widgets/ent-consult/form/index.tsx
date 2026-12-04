import type { ChangeEvent, FormEvent } from 'react';
import { Btn } from '../../../design/ui';
import type { FormData, FormErrors } from '../types';

interface Props {
  formData: FormData;
  formErrors: FormErrors;
  isSubmitting: boolean;
  showSuccessMessage: boolean;
  captchaText: string;
  onFieldChange: (field: keyof FormData, value: string | boolean) => void;
  onCheckboxChange: (value: string) => void;
  onValidateField: (field: keyof FormData, value: string | boolean) => void;
  onRefreshCaptcha: () => void;
  onSubmit: (e: FormEvent) => void;
}

const CONTENT_TYPES = [
  { value: 'image', label: '图片检测' },
  { value: 'audio', label: '音频检测' },
  { value: 'video', label: '视频检测' },
  { value: 'text', label: '文本检测' },
];

const INPUT_BASE = 'w-full bg-white px-3 py-2.5 text-[14px] outline-none';
const LABEL = 'block text-[13px] font-medium';

export default function EnterpriseConsultForm({
  formData,
  formErrors,
  isSubmitting,
  showSuccessMessage,
  captchaText,
  onFieldChange,
  onCheckboxChange,
  onValidateField,
  onRefreshCaptcha,
  onSubmit,
}: Props) {
  const fieldStyle = (hasError: boolean) => ({
    borderColor: hasError ? 'var(--dg-forged)' : 'var(--dg-line-2)',
    borderRadius: 2
  });

  const onFileInput = (field: keyof FormData) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    onFieldChange(field, e.target.value);

  return (
    <div className="dg-card p-7">
      {showSuccessMessage && (
        <div className="border-l-2 py-3 pl-4" style={{ borderColor: 'var(--dg-clear)', background: 'var(--dg-clear-soft)' }}>
          <div className="dg-num text-[11px]" style={{ color: 'var(--dg-clear)' }}>RECEIVED</div>
          <h3 className="mt-1 text-[15px] font-semibold">提交成功</h3>
          <p className="dg-small mt-1">我们已收到您的咨询需求，将在 24 小时内与您联系。</p>
        </div>
      )}

      {!showSuccessMessage && (
        <form onSubmit={onSubmit} className="space-y-9">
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
                  onBlur={(e) => onValidateField('companyName', e.target.value)}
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
                  onBlur={(e) => onValidateField('contactPerson', e.target.value)}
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
                  onBlur={(e) => onValidateField('contactPhone', e.target.value)}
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
                  onBlur={(e) => onValidateField('contactEmail', e.target.value)}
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
                  onBlur={(e) => onValidateField('consultationType', e.target.value)}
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
                          onChange={() => onCheckboxChange(item.value)}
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
                  onBlur={(e) => onValidateField('specificNeeds', e.target.value)}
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
                  onBlur={(e) => onValidateField('captchaCode', e.target.value)}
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
                    onClick={onRefreshCaptcha}
                    className="dg-num flex h-11 flex-1 cursor-pointer select-none items-center justify-center border text-[16px] tracking-[0.14em]"
                    style={{ borderColor: 'var(--dg-line-2)', background: captchaText === '点击刷新' ? 'var(--dg-surface-2)' : 'var(--dg-surface)', borderRadius: 2, color: captchaText === '点击刷新' ? 'var(--dg-ink-3)' : 'var(--dg-ink)' }}
                    title="点击刷新验证码"
                  >
                    {captchaText}
                  </div>
                  <Btn type="button" variant="ghost" size="sm" onClick={onRefreshCaptcha}>换一个</Btn>
                </div>
              </div>
            </div>

            <label className="mt-5 flex cursor-pointer items-start gap-3">
              <input
                type="checkbox"
                checked={formData.userAgreement}
                onChange={(e) => onFieldChange('userAgreement', e.target.checked)}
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
  );
}