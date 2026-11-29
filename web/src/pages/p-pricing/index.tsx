

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

const PricingPage: React.FC = () => {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '定价 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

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
              <Link to="/pricing" className="text-primary font-medium border-b-2 border-primary py-1">定价</Link>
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
              onClick={handleMobileMenuToggle}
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
            <Link to="/enterprise-consult" className="flex items-center space-x-3 px-3 py-2 rounded-lg text-text-secondary hover:bg-gray-100 hover:text-primary transition-colors">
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
        <section className="bg-white border-b border-border-light">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-3xl font-bold text-text-primary">定价</h1>
                <nav className="mt-2">
                  <ol className="flex items-center space-x-2 text-sm text-text-secondary">
                    <li><Link to="/home" className="hover:text-primary">首页</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li className="text-text-primary">定价</li>
                  </ol>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 免费额度说明 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">免费公众服务</h2>
              <p className="text-lg text-text-secondary">为普通用户提供基础的媒体真伪检测服务</p>
            </div>
            
            <div className="bg-gradient-to-br from-primary/5 to-secondary/5 rounded-2xl shadow-card p-8">
              <div className="grid md:grid-cols-4 gap-8">
                <div className="text-center">
                  <div className="w-16 h-16 bg-primary/10 rounded-2xl flex items-center justify-center mx-auto mb-4">
                    <i className="fas fa-image text-primary text-2xl"></i>
                  </div>
                  <h3 className="font-semibold text-text-primary mb-2">图片检测</h3>
                  <p className="text-2xl font-bold text-primary">50次/月</p>
                  <p className="text-sm text-text-secondary mt-1">支持JPG、PNG、WEBP</p>
                </div>
                
                <div className="text-center">
                  <div className="w-16 h-16 bg-secondary/10 rounded-2xl flex items-center justify-center mx-auto mb-4">
                    <i className="fas fa-microphone text-secondary text-2xl"></i>
                  </div>
                  <h3 className="font-semibold text-text-primary mb-2">音频检测</h3>
                  <p className="text-2xl font-bold text-secondary">30次/月</p>
                  <p className="text-sm text-text-secondary mt-1">支持MP3、WAV、FLAC</p>
                </div>
                
                <div className="text-center">
                  <div className="w-16 h-16 bg-tertiary/10 rounded-2xl flex items-center justify-center mx-auto mb-4">
                    <i className="fas fa-video text-tertiary text-2xl"></i>
                  </div>
                  <h3 className="font-semibold text-text-primary mb-2">视频检测</h3>
                  <p className="text-2xl font-bold text-tertiary">10次/月</p>
                  <p className="text-sm text-text-secondary mt-1">支持MP4、AVI、MOV</p>
                </div>
                
                <div className="text-center">
                  <div className="w-16 h-16 bg-warning/10 rounded-2xl flex items-center justify-center mx-auto mb-4">
                    <i className="fas fa-file-alt text-warning text-2xl"></i>
                  </div>
                  <h3 className="font-semibold text-text-primary mb-2">文本检测</h3>
                  <p className="text-2xl font-bold text-warning">100次/月</p>
                  <p className="text-sm text-text-secondary mt-1">无字数限制</p>
                </div>
              </div>
              
              <div className="mt-8 p-6 bg-white/50 rounded-xl">
                <h4 className="font-semibold text-text-primary mb-4">使用限制：</h4>
                <div className="grid md:grid-cols-2 gap-4 text-sm text-text-secondary">
                  <div className="flex items-center">
                    <i className="fas fa-info-circle text-info mr-2"></i>
                    单文件大小限制：图片10MB，音频50MB，视频200MB
                  </div>
                  <div className="flex items-center">
                    <i className="fas fa-info-circle text-info mr-2"></i>
                    检测结果为基础版报告
                  </div>
                  <div className="flex items-center">
                    <i className="fas fa-info-circle text-info mr-2"></i>
                    处理优先级：标准
                  </div>
                  <div className="flex items-center">
                    <i className="fas fa-info-circle text-info mr-2"></i>
                    支持异议处理
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* API计费标准 */}
        <section className="py-16 bg-bg-secondary">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">API按量计费</h2>
              <p className="text-lg text-text-secondary">灵活的按量计费模式，按需付费，降低成本</p>
            </div>
            
            <div className="bg-white rounded-2xl shadow-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="bg-bg-secondary">
                    <tr>
                      <th className="px-6 py-4 text-left text-sm font-semibold text-text-primary">检测类型</th>
                      <th className="px-6 py-4 text-left text-sm font-semibold text-text-primary">单价（元/次）</th>
                      <th className="px-6 py-4 text-left text-sm font-semibold text-text-primary">批量优惠（1000+次）</th>
                      <th className="px-6 py-4 text-left text-sm font-semibold text-text-primary">企业优惠（10000+次）</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-light">
                    <tr className="hover:bg-bg-primary transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center">
                          <i className="fas fa-image text-primary mr-3"></i>
                          <span className="font-medium">图片检测</span>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-text-primary font-semibold">¥0.5</td>
                      <td className="px-6 py-4 text-success font-semibold">¥0.3</td>
                      <td className="px-6 py-4 text-success font-semibold">¥0.2</td>
                    </tr>
                    <tr className="hover:bg-bg-primary transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center">
                          <i className="fas fa-microphone text-secondary mr-3"></i>
                          <span className="font-medium">音频检测</span>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-text-primary font-semibold">¥2.0</td>
                      <td className="px-6 py-4 text-success font-semibold">¥1.5</td>
                      <td className="px-6 py-4 text-success font-semibold">¥1.0</td>
                    </tr>
                    <tr className="hover:bg-bg-primary transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center">
                          <i className="fas fa-video text-tertiary mr-3"></i>
                          <span className="font-medium">视频检测</span>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-text-primary font-semibold">¥10.0</td>
                      <td className="px-6 py-4 text-success font-semibold">¥8.0</td>
                      <td className="px-6 py-4 text-success font-semibold">¥6.0</td>
                    </tr>
                    <tr className="hover:bg-bg-primary transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center">
                          <i className="fas fa-file-alt text-warning mr-3"></i>
                          <span className="font-medium">文本检测</span>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-text-primary font-semibold">¥0.2</td>
                      <td className="px-6 py-4 text-success font-semibold">¥0.15</td>
                      <td className="px-6 py-4 text-success font-semibold">¥0.1</td>
                    </tr>
                    <tr className="hover:bg-bg-primary transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center">
                          <i className="fas fa-layer-group text-info mr-3"></i>
                          <span className="font-medium">批量检测</span>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-text-secondary">按组合计费</td>
                      <td className="px-6 py-4 text-text-secondary">享受额外9折</td>
                      <td className="px-6 py-4 text-text-secondary">享受额外8折</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </section>

        {/* 企业套餐对比 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">企业套餐</h2>
              <p className="text-lg text-text-secondary">为不同规模企业提供专业的检测解决方案</p>
            </div>
            
            <div className="grid md:grid-cols-3 gap-8">
              {/* 基础版 */}
              <div className={`${styles.priceCard} bg-white rounded-2xl shadow-card p-8 relative`}>
                <div className="text-center mb-6">
                  <h3 className="text-xl font-bold text-text-primary mb-2">基础版</h3>
                  <div className="text-3xl font-bold text-primary mb-1">¥2,999</div>
                  <div className="text-sm text-text-secondary">/月</div>
                </div>
                
                <div className="space-y-3 mb-8">
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">图片检测：5000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">音频检测：2000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">视频检测：500次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">文本检测：10000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">API密钥：2个</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">详细版报告</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-times ${styles.featureCross} mr-3`}></i>
                    <span className="text-sm text-text-secondary">批量检测API</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-times ${styles.featureCross} mr-3`}></i>
                    <span className="text-sm text-text-secondary">技术支持</span>
                  </div>
                </div>
                
                <button 
                  onClick={() => handlePackagePurchase('basic')}
                  className={`w-full ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                >
                  立即购买
                </button>
              </div>
              
              {/* 标准版 */}
              <div className={`${styles.priceCard} bg-white rounded-2xl shadow-card p-8 relative ${styles.popular}`}>
                <div className="text-center mb-6">
                  <h3 className="text-xl font-bold text-text-primary mb-2">标准版</h3>
                  <div className="text-3xl font-bold text-primary mb-1">¥8,999</div>
                  <div className="text-sm text-text-secondary">/月</div>
                </div>
                
                <div className="space-y-3 mb-8">
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">图片检测：20000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">音频检测：8000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">视频检测：2000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">文本检测：50000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">API密钥：5个</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">详细版报告</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">批量检测API</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">7×12小时技术支持</span>
                  </div>
                </div>
                
                <button 
                  onClick={() => handlePackagePurchase('standard')}
                  className={`w-full ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                >
                  立即购买
                </button>
              </div>
              
              {/* 高级版 */}
              <div className={`${styles.priceCard} bg-white rounded-2xl shadow-card p-8 relative`}>
                <div className="text-center mb-6">
                  <h3 className="text-xl font-bold text-text-primary mb-2">高级版</h3>
                  <div className="text-3xl font-bold text-primary mb-1">¥29,999</div>
                  <div className="text-sm text-text-secondary">/月</div>
                </div>
                
                <div className="space-y-3 mb-8">
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">图片检测：100000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">音频检测：40000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">视频检测：10000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">文本检测：200000次/月</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">API密钥：10个</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">详细版报告</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">批量检测API</span>
                  </div>
                  <div className="flex items-center">
                    <i className={`fas fa-check ${styles.featureCheck} mr-3`}></i>
                    <span className="text-sm text-text-secondary">7×24小时技术支持</span>
                  </div>
                </div>
                
                <button 
                  onClick={() => handlePackagePurchase('premium')}
                  className={`w-full ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                >
                  立即购买
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* SaaS订阅选项 */}
        <section className="py-16 bg-bg-secondary">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">SaaS订阅服务</h2>
              <p className="text-lg text-text-secondary">全托管的云端解决方案，让您专注于业务核心</p>
            </div>
            
            <div className="bg-white rounded-2xl shadow-card p-8">
              <div className="grid md:grid-cols-2 gap-8 items-center">
                <div>
                  <h3 className="text-2xl font-bold text-text-primary mb-6">SaaS订阅优势</h3>
                  <div className="space-y-4">
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-primary/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-cloud text-primary"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">全托管服务</h4>
                        <p className="text-sm text-text-secondary">无需部署和维护基础设施，即开即用</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-secondary/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-rocket text-secondary"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">快速集成</h4>
                        <p className="text-sm text-text-secondary">简单易用的API，10分钟内完成集成</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-tertiary/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-shield-alt text-tertiary"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">企业级安全</h4>
                        <p className="text-sm text-text-secondary">数据加密、访问控制、合规认证</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-warning/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-chart-line text-warning"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">弹性扩展</h4>
                        <p className="text-sm text-text-secondary">根据业务需求自动扩展计算资源</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-success/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-headset text-success"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">专业支持</h4>
                        <p className="text-sm text-text-secondary">7×24小时技术支持和专业咨询服务</p>
                      </div>
                    </div>
                  </div>
                </div>
                
                <div className="bg-gradient-to-br from-primary/5 to-secondary/5 rounded-2xl p-6">
                  <h4 className="text-xl font-bold text-text-primary mb-4 text-center">订阅价格</h4>
                  <div className="space-y-4">
                    <div className="bg-white rounded-xl p-4">
                      <div className="flex justify-between items-center">
                        <span className="font-medium text-text-primary">基础订阅</span>
                        <span className="text-2xl font-bold text-primary">¥5,999<span className="text-sm font-normal">/月</span></span>
                      </div>
                      <p className="text-sm text-text-secondary mt-2">适合小型企业，包含基础检测功能</p>
                    </div>
                    <div className="bg-white rounded-xl p-4">
                      <div className="flex justify-between items-center">
                        <span className="font-medium text-text-primary">企业订阅</span>
                        <span className="text-2xl font-bold text-primary">¥19,999<span className="text-sm font-normal">/月</span></span>
                      </div>
                      <p className="text-sm text-text-secondary mt-2">适合中型企业，包含完整功能</p>
                    </div>
                    <div className="bg-white rounded-xl p-4">
                      <div className="flex justify-between items-center">
                        <span className="font-medium text-text-primary">高级订阅</span>
                        <span className="text-2xl font-bold text-primary">¥59,999<span className="text-sm font-normal">/月</span></span>
                      </div>
                      <p className="text-sm text-text-secondary mt-2">适合大型企业，包含定制化服务</p>
                    </div>
                  </div>
                  <button 
                    onClick={handleSaasConsult}
                    className={`w-full mt-6 ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                  >
                    咨询详情
                  </button>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 私有化部署方案 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">私有化部署</h2>
              <p className="text-lg text-text-secondary">为对数据安全有严格要求的企业提供本地化部署方案</p>
            </div>
            
            <div className="bg-gradient-to-br from-primary/5 to-secondary/5 rounded-2xl shadow-card p-8">
              <div className="grid md:grid-cols-2 gap-8 items-center">
                <div>
                  <h3 className="text-2xl font-bold text-text-primary mb-6">私有化部署优势</h3>
                  <div className="space-y-4">
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-danger/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-lock text-danger"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">数据本地化</h4>
                        <p className="text-sm text-text-secondary">所有数据存储在企业内部，确保数据安全</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-warning/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-cogs text-warning"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">定制化配置</h4>
                        <p className="text-sm text-text-secondary">根据企业需求定制检测模型和参数</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-success/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-server text-success"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">独立部署</h4>
                        <p className="text-sm text-text-secondary">独立的服务器和网络环境，避免外部依赖</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-info/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-shield-alt text-info"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">合规认证</h4>
                        <p className="text-sm text-text-secondary">满足金融、政府等行业的合规要求</p>
                      </div>
                    </div>
                    <div className="flex items-start space-x-4">
                      <div className="w-12 h-12 bg-tertiary/10 rounded-xl flex items-center justify-center flex-shrink-0 mt-1">
                        <i className="fas fa-handshake text-tertiary"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">专属支持</h4>
                        <p className="text-sm text-text-secondary">专属技术团队支持和定期维护服务</p>
                      </div>
                    </div>
                  </div>
                </div>
                
                <div className="bg-white rounded-2xl p-6 text-center">
                  <div className="w-20 h-20 bg-gradient-to-br from-danger to-warning rounded-2xl flex items-center justify-center mx-auto mb-6">
                    <i className="fas fa-building text-white text-3xl"></i>
                  </div>
                  <h4 className="text-xl font-bold text-text-primary mb-4">定制化报价</h4>
                  <p className="text-text-secondary mb-6">
                    私有化部署根据企业规模、功能需求、部署环境等因素定制报价，
                    请联系我们获取详细方案和报价。
                  </p>
                  <div className="space-y-4">
                    <button 
                      onClick={handlePrivateConsult}
                      className={`w-full ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                    >
                      联系我们
                    </button>
                    <div className="text-sm text-text-secondary">
                      <p>电话：400-888-9999</p>
                      <p>邮箱：sales@deepguardian.com</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 行动号召 */}
        <section className="py-16 bg-gradient-to-br from-primary to-secondary text-white">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <h2 className="text-3xl font-bold mb-6">选择适合您的方案</h2>
            <p className="text-xl mb-8 opacity-90">
              无论您是个人用户还是企业机构，DeepGuardian都能为您提供专业的媒体真伪检测服务
            </p>
            <div className="flex flex-col sm:flex-row gap-4 justify-center">
              <Link 
                to="/free-detect" 
                className="bg-white text-primary px-8 py-4 rounded-xl font-semibold text-lg shadow-lg hover:shadow-xl transition-all hover:-translate-y-1"
              >
                <i className="fas fa-search mr-2"></i>
                立即免费检测
              </Link>
              <Link 
                to="/enterprise-consult" 
                className="border-2 border-white text-white px-8 py-4 rounded-xl font-semibold text-lg hover:bg-white hover:text-primary transition-all hover:-translate-y-1"
              >
                <i className="fas fa-building mr-2"></i>
                咨询企业方案
              </Link>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
};

export default PricingPage;

