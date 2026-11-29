

import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import styles from './styles.module.css';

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

const EnterpriseConsultPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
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

  // 设置页面标题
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
  const handleSubmit = async (e: React.FormEvent) => {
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
    <div className={styles.pageWrapper}>
      {/* 顶部导航栏 */}
      <header className="fixed top-0 left-0 right-0 bg-white shadow-sm z-50 h-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            {/* Logo */}
            <div className="flex items-center">
              <div className="flex-shrink-0">
                <div className="flex items-center space-x-3">
                  <div className="w-8 h-8 bg-gradient-to-br from-primary to-secondary rounded-lg flex items-center justify-center">
                    <i className="fas fa-shield-alt text-white text-sm"></i>
                  </div>
                  <span className="text-xl font-bold text-text-primary">DeepGuardian</span>
                </div>
              </div>
            </div>
            
            {/* 主导航菜单 */}
            <nav className="hidden md:flex items-center space-x-8">
              <Link to="/home" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>首页</Link>
              <Link to="/free-detect" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>免费检测</Link>
              <Link to="/smart-consult" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>智能咨询</Link>
              <Link to="/solution" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>解决方案</Link>
              <Link to="/tech-adv" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>技术优势</Link>
              <Link to="/pricing" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>定价</Link>
              <Link to="/api-doc" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>API文档</Link>
              <Link to="/about-us" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>关于我们</Link>
            </nav>
            
            {/* 用户操作区 */}
            <div className="flex items-center space-x-4">
              <button className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100 transition-colors">
                <i className="fas fa-search"></i>
              </button>
              <Link to="/login" className={`text-text-secondary hover:text-primary ${styles.navLink}`}>登录</Link>
              <Link to="/register" className={`${styles.btnPrimary} text-white px-4 py-2 rounded-lg font-medium`}>注册</Link>
            </div>
            
            {/* 移动端菜单按钮 */}
            <button 
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              className="md:hidden p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100"
            >
              <i className="fas fa-bars"></i>
            </button>
          </div>
        </div>
      </header>

      {/* 左侧菜单 */}
      <aside className={`fixed left-0 top-16 bottom-0 w-60 bg-white shadow-sm z-40 transform transition-transform duration-300 ${isMobileMenuOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}`}>
        <div className="p-4">
          <nav className="space-y-2">
            <Link to="/home" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-home w-5"></i>
              <span>首页</span>
            </Link>
            <Link to="/free-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-search w-5"></i>
              <span>免费检测</span>
            </Link>
            <Link to="/smart-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-comments w-5"></i>
              <span>智能咨询</span>
            </Link>
            <Link to="/enterprise-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
              <i className="fas fa-building w-5"></i>
              <span>企业方案</span>
            </Link>
            <Link to="/judicial-detect" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-balance-scale w-5"></i>
              <span>司法检测</span>
            </Link>
            <Link to="/user-center" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-user w-5"></i>
              <span>个人中心</span>
            </Link>
            <Link to="/api-manage" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
              <i className="fas fa-code w-5"></i>
              <span>API管理</span>
            </Link>
          </nav>
        </div>
      </aside>

      {/* 主内容区 */}
      <main className="ml-60 mt-16 min-h-screen">
        {/* 页面头部 */}
        <section className="bg-white border-b border-border-light py-6">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-2xl font-bold text-text-primary">企业方案咨询</h1>
                <nav className="mt-1">
                  <ol className="flex items-center space-x-2 text-sm text-text-secondary">
                    <li><Link to="/home" className={`hover:text-primary ${styles.navLink}`}>首页</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li className="text-text-primary">企业方案咨询</li>
                  </ol>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 咨询表单区域 */}
        <section className="py-16 bg-bg-secondary">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">联系我们</h2>
              <p className="text-lg text-text-secondary">
                填写下方表单，我们的专业团队将在24小时内与您联系，为您提供定制化的媒体真伪检测解决方案
              </p>
            </div>

            <div className="bg-white rounded-2xl shadow-card p-8 animate-fade-in">
              {/* 成功提示 */}
              {showSuccessMessage && (
                <div className={`${styles.successMessage} text-white p-6 rounded-xl mb-6`}>
                  <div className="flex items-center">
                    <i className="fas fa-check-circle text-2xl mr-3"></i>
                    <div>
                      <h3 className="font-semibold text-lg">提交成功！</h3>
                      <p className="text-sm opacity-90">我们已收到您的咨询需求，将在24小时内与您联系。</p>
                    </div>
                  </div>
                </div>
              )}

              {/* 咨询表单 */}
              {!showSuccessMessage && (
                <form onSubmit={handleSubmit} className="space-y-6">
                  {/* 企业信息 */}
                  <div className="space-y-4">
                    <h3 className="text-lg font-semibold text-text-primary border-b border-border-light pb-2">企业信息</h3>
                    
                    <div className="grid md:grid-cols-2 gap-6">
                      <div className="space-y-2">
                        <label htmlFor="company-name" className="block text-sm font-medium text-text-primary">
                          企业名称 <span className="text-danger">*</span>
                        </label>
                        <input 
                          type="text" 
                          id="company-name" 
                          value={formData.companyName}
                          onChange={(e) => handleInputChange('companyName', e.target.value)}
                          onBlur={(e) => validateField('companyName', e.target.value)}
                          className={`w-full px-4 py-3 border rounded-lg ${styles.formInputFocus} ${
                            formErrors.companyName ? styles.formError : formData.companyName && !formErrors.companyName ? styles.formSuccess : 'border-border-light'
                          }`}
                          placeholder="请输入企业名称"
                          required
                        />
                        {formErrors.companyName && (
                          <div className="text-danger text-sm">请输入企业名称</div>
                        )}
                      </div>

                      <div className="space-y-2">
                        <label htmlFor="contact-person" className="block text-sm font-medium text-text-primary">
                          联系人 <span className="text-danger">*</span>
                        </label>
                        <input 
                          type="text" 
                          id="contact-person" 
                          value={formData.contactPerson}
                          onChange={(e) => handleInputChange('contactPerson', e.target.value)}
                          onBlur={(e) => validateField('contactPerson', e.target.value)}
                          className={`w-full px-4 py-3 border rounded-lg ${styles.formInputFocus} ${
                            formErrors.contactPerson ? styles.formError : formData.contactPerson && !formErrors.contactPerson ? styles.formSuccess : 'border-border-light'
                          }`}
                          placeholder="请输入联系人姓名"
                          required
                        />
                        {formErrors.contactPerson && (
                          <div className="text-danger text-sm">请输入联系人姓名</div>
                        )}
                      </div>
                    </div>

                    <div className="grid md:grid-cols-2 gap-6">
                      <div className="space-y-2">
                        <label htmlFor="contact-phone" className="block text-sm font-medium text-text-primary">
                          联系电话 <span className="text-danger">*</span>
                        </label>
                        <input 
                          type="tel" 
                          id="contact-phone" 
                          value={formData.contactPhone}
                          onChange={(e) => handleInputChange('contactPhone', e.target.value)}
                          onBlur={(e) => validateField('contactPhone', e.target.value)}
                          className={`w-full px-4 py-3 border rounded-lg ${styles.formInputFocus} ${
                            formErrors.contactPhone ? styles.formError : formData.contactPhone && !formErrors.contactPhone ? styles.formSuccess : 'border-border-light'
                          }`}
                          placeholder="请输入联系电话"
                          required
                        />
                        {formErrors.contactPhone && (
                          <div className="text-danger text-sm">请输入正确的联系电话</div>
                        )}
                      </div>

                      <div className="space-y-2">
                        <label htmlFor="contact-email" className="block text-sm font-medium text-text-primary">
                          邮箱 <span className="text-danger">*</span>
                        </label>
                        <input 
                          type="email" 
                          id="contact-email" 
                          value={formData.contactEmail}
                          onChange={(e) => handleInputChange('contactEmail', e.target.value)}
                          onBlur={(e) => validateField('contactEmail', e.target.value)}
                          className={`w-full px-4 py-3 border rounded-lg ${styles.formInputFocus} ${
                            formErrors.contactEmail ? styles.formError : formData.contactEmail && !formErrors.contactEmail ? styles.formSuccess : 'border-border-light'
                          }`}
                          placeholder="请输入邮箱地址"
                          required
                        />
                        {formErrors.contactEmail && (
                          <div className="text-danger text-sm">请输入正确的邮箱地址</div>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* 咨询需求 */}
                  <div className="space-y-4">
                    <h3 className="text-lg font-semibold text-text-primary border-b border-border-light pb-2">咨询需求</h3>
                    
                    <div className="space-y-2">
                      <label htmlFor="consultation-type" className="block text-sm font-medium text-text-primary">
                        咨询类型 <span className="text-danger">*</span>
                      </label>
                      <select 
                        id="consultation-type" 
                        value={formData.consultationType}
                        onChange={(e) => handleInputChange('consultationType', e.target.value)}
                        onBlur={(e) => validateField('consultationType', e.target.value)}
                        className={`w-full px-4 py-3 border rounded-lg ${styles.formInputFocus} ${
                          formErrors.consultationType ? styles.formError : formData.consultationType && !formErrors.consultationType ? styles.formSuccess : 'border-border-light'
                        }`}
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
                        <div className="text-danger text-sm">请选择咨询类型</div>
                      )}
                    </div>

                    <div className="space-y-2">
                      <label className="block text-sm font-medium text-text-primary">
                        需要检测的内容类型（可多选）
                      </label>
                      <div className="grid md:grid-cols-2 gap-4">
                        {[
                          { value: 'image', label: '图片检测' },
                          { value: 'audio', label: '音频检测' },
                          { value: 'video', label: '视频检测' },
                          { value: 'text', label: '文本检测' }
                        ].map((item) => (
                          <label key={item.value} className="flex items-center space-x-2 cursor-pointer">
                            <input 
                              type="checkbox" 
                              value={item.value}
                              checked={formData.contentTypes.includes(item.value)}
                              onChange={() => handleCheckboxChange(item.value)}
                              className="text-primary focus:ring-primary"
                            />
                            <span className="text-sm text-text-primary">{item.label}</span>
                          </label>
                        ))}
                      </div>
                    </div>

                    <div className="space-y-2">
                      <label htmlFor="expected-volume" className="block text-sm font-medium text-text-primary">
                        预计月检测量
                      </label>
                      <select 
                        id="expected-volume" 
                        value={formData.expectedVolume}
                        onChange={(e) => handleInputChange('expectedVolume', e.target.value)}
                        className={`w-full px-4 py-3 border border-border-light rounded-lg ${styles.formInputFocus}`}
                      >
                        <option value="">请选择预计月检测量</option>
                        <option value="less-1k">少于1000次</option>
                        <option value="1k-10k">1000-10000次</option>
                        <option value="10k-100k">10000-100000次</option>
                        <option value="100k-1m">100000-1000000次</option>
                        <option value="more-1m">100万次以上</option>
                      </select>
                    </div>

                    <div className="space-y-2">
                      <label htmlFor="specific-needs" className="block text-sm font-medium text-text-primary">
                        具体需求描述 <span className="text-danger">*</span>
                      </label>
                      <textarea 
                        id="specific-needs" 
                        rows={5}
                        value={formData.specificNeeds}
                        onChange={(e) => handleInputChange('specificNeeds', e.target.value)}
                        onBlur={(e) => validateField('specificNeeds', e.target.value)}
                        className={`w-full px-4 py-3 border rounded-lg ${styles.formInputFocus} resize-none ${
                          formErrors.specificNeeds ? styles.formError : formData.specificNeeds && !formErrors.specificNeeds ? styles.formSuccess : 'border-border-light'
                        }`}
                        placeholder="请详细描述您的需求，例如：需要检测的内容类型、预期效果、特殊要求等"
                        required
                      />
                      {formErrors.specificNeeds && (
                        <div className="text-danger text-sm">请描述您的具体需求</div>
                      )}
                      <div className="text-xs text-text-secondary">建议详细描述您的需求，以便我们为您提供更精准的方案</div>
                    </div>
                  </div>

                  {/* 验证码 */}
                  <div className="space-y-4">
                    <div className="grid md:grid-cols-2 gap-4">
                      <div className="space-y-2">
                        <label htmlFor="captcha-code" className="block text-sm font-medium text-text-primary">
                          验证码 <span className="text-danger">*</span>
                        </label>
                        <input 
                          type="text" 
                          id="captcha-code" 
                          value={formData.captchaCode}
                          onChange={(e) => handleInputChange('captchaCode', e.target.value)}
                          onBlur={(e) => validateField('captchaCode', e.target.value)}
                          className={`w-full px-4 py-3 border rounded-lg ${styles.formInputFocus} ${
                            formErrors.captchaCode ? styles.formError : formData.captchaCode && !formErrors.captchaCode ? styles.formSuccess : 'border-border-light'
                          }`}
                          placeholder="请输入验证码"
                          required
                        />
                        {formErrors.captchaCode && (
                          <div className="text-danger text-sm">请输入验证码</div>
                        )}
                      </div>
                      <div className="space-y-2">
                        <label className="block text-sm font-medium text-text-primary">
                          验证码图片
                        </label>
                        <div className="flex space-x-2">
                          <div 
                            onClick={refreshCaptcha}
                            className="flex-1 h-12 bg-bg-secondary rounded-lg flex items-center justify-center cursor-pointer hover:bg-gray-200 transition-colors"
                          >
                            <span className={`text-sm ${captchaText === '点击刷新' ? 'text-text-secondary' : 'text-primary font-mono text-lg'}`}>
                              {captchaText}
                            </span>
                          </div>
                          <button 
                            type="button" 
                            onClick={refreshCaptcha}
                            className="px-4 py-3 bg-primary text-white rounded-lg hover:bg-blue-600 transition-colors"
                          >
                            <i className="fas fa-sync-alt"></i>
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* 用户协议 */}
                  <div className="space-y-2">
                    <label className="flex items-start space-x-3 cursor-pointer">
                      <input 
                        type="checkbox" 
                        checked={formData.userAgreement}
                        onChange={(e) => handleInputChange('userAgreement', e.target.checked)}
                        className="mt-1 text-primary focus:ring-primary"
                        required
                      />
                      <span className="text-sm text-text-primary">
                        我已阅读并同意
                        <a href="#" className="text-primary hover:underline">《用户服务协议》</a>
                        和
                        <a href="#" className="text-primary hover:underline">《隐私政策》</a>
                      </span>
                    </label>
                    {formErrors.userAgreement && (
                      <div className="text-danger text-sm">请同意用户服务协议和隐私政策</div>
                    )}
                  </div>

                  {/* 提交按钮 */}
                  <div className="pt-6 border-t border-border-light">
                    <button 
                      type="submit" 
                      disabled={isSubmitting}
                      className={`w-full ${styles.btnPrimary} text-white py-4 rounded-xl font-semibold text-lg shadow-lg`}
                    >
                      {isSubmitting ? (
                        <>
                          <i className="fas fa-spinner fa-spin mr-2"></i>
                          提交中...
                        </>
                      ) : (
                        <>
                          <i className="fas fa-paper-plane mr-2"></i>
                          提交咨询需求
                        </>
                      )}
                    </button>
                  </div>
                </form>
              )}
            </div>

            {/* 联系方式 */}
            <div className="mt-12 bg-white rounded-2xl shadow-card p-8">
              <div className="text-center mb-8">
                <h3 className="text-xl font-bold text-text-primary mb-2">其他联系方式</h3>
                <p className="text-text-secondary">如果您需要立即咨询，也可以通过以下方式联系我们</p>
              </div>
              
              <div className="grid md:grid-cols-3 gap-8 text-center">
                <div className="space-y-3">
                  <div className="w-16 h-16 bg-gradient-to-br from-primary to-tertiary rounded-2xl flex items-center justify-center mx-auto">
                    <i className="fas fa-phone text-white text-2xl"></i>
                  </div>
                  <h4 className="font-semibold text-text-primary">电话咨询</h4>
                  <p className="text-text-secondary text-sm">400-888-9999</p>
                  <p className="text-xs text-text-secondary">工作日 9:00-18:00</p>
                </div>
                
                <div className="space-y-3">
                  <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-2xl flex items-center justify-center mx-auto">
                    <i className="fas fa-envelope text-white text-2xl"></i>
                  </div>
                  <h4 className="font-semibold text-text-primary">邮箱联系</h4>
                  <p className="text-text-secondary text-sm">business@deepguardian.com</p>
                  <p className="text-xs text-text-secondary">24小时内回复</p>
                </div>
                
                <div className="space-y-3">
                  <div className="w-16 h-16 bg-gradient-to-br from-tertiary to-success rounded-2xl flex items-center justify-center mx-auto">
                    <i className="fab fa-weixin text-white text-2xl"></i>
                  </div>
                  <h4 className="font-semibold text-text-primary">微信咨询</h4>
                  <p className="text-text-secondary text-sm">DeepGuardian</p>
                  <p className="text-xs text-text-secondary">添加微信获取专属服务</p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
};

export default EnterpriseConsultPage;

