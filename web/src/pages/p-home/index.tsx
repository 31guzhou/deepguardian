

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

const HomePage: React.FC = () => {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const originalTitle = document.title;
    document.title = 'DeepGuardian - 智能媒体真伪检测平台';
    return () => { document.title = originalTitle; };
  }, []);

  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  const handleSearchClick = () => {
    // 搜索功能实现
    console.log('搜索功能');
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
              <Link to="/home" className="text-primary font-medium border-b-2 border-primary py-1">首页</Link>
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
              <button 
                onClick={handleSearchClick}
                className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100 transition-colors"
              >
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
            <Link to="/home" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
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
        {/* 页面头部横幅 */}
        <section className={`${styles.gradientBg} text-white py-20 animate-fade-in`}>
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center">
              <h1 className="text-5xl font-bold mb-6 animate-slide-up">
                智能媒体真伪检测：AI驱动的精准识别平台
              </h1>
              <p className="text-xl mb-8 opacity-90 animate-slide-up" style={{animationDelay: '0.2s'}}>
                通过AI驱动的多智能体协同作战，为您提供高效、准确、权威的媒体内容真伪鉴别服务
              </p>
              <div className="flex flex-col sm:flex-row gap-4 justify-center animate-slide-up" style={{animationDelay: '0.4s'}}>
                <Link to="/free-detect" className={`${styles.btnPrimary} text-white px-8 py-4 rounded-xl font-semibold text-lg shadow-lg`}>
                  <i className="fas fa-search mr-2"></i>
                  立即免费检测
                </Link>
                <Link to="/enterprise-consult" className={`${styles.btnSecondary} text-white px-8 py-4 rounded-xl font-semibold text-lg shadow-lg`}>
                  <i className="fas fa-building mr-2"></i>
                  咨询企业方案
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* 核心价值展示区 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">核心价值</h2>
              <p className="text-lg text-text-secondary">为不同用户群体提供专业的媒体真伪检测解决方案</p>
            </div>
            
            <div className="grid md:grid-cols-3 gap-8">
              {/* 免费公众服务 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.1s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-primary to-tertiary rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-users text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">免费公众服务</h3>
                <p className="text-text-secondary mb-6">为普通用户提供图片、音频、视频、文本的免费检测服务，帮助辨别信息真伪，提升防骗能力。</p>
                <ul className="space-y-2 text-sm text-text-secondary">
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    多类型内容检测
                  </li>
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    检测结果解读
                  </li>
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    防骗知识问答
                  </li>
                </ul>
              </div>
              
              {/* 企业API服务 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.2s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-rocket text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">企业API服务</h3>
                <p className="text-text-secondary mb-6">为企业用户提供高效、可扩展的API接口和定制化解决方案，解决内容审核和反欺诈难题。</p>
                <ul className="space-y-2 text-sm text-text-secondary">
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    批量内容检测
                  </li>
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    实时检测接口
                  </li>
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    自定义参数配置
                  </li>
                </ul>
              </div>
              
              {/* 司法解决方案 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.3s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-danger to-warning rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-gavel text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">司法解决方案</h3>
                <p className="text-text-secondary mb-6">为司法与执法机构提供具备法律效力的数字证据验证服务，辅助案件侦破和司法公正。</p>
                <ul className="space-y-2 text-sm text-text-secondary">
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    法律效力报告
                  </li>
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    证据链保存
                  </li>
                  <li className="flex items-center">
                    <i className="fas fa-check text-success mr-2"></i>
                    专家复核支持
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </section>

        {/* 技术优势简介 */}
        <section className="py-16 bg-bg-secondary">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">技术优势</h2>
              <p className="text-lg text-text-secondary">多智能体协同作战，打造专业的媒体真伪检测系统</p>
            </div>
            
            <div className="bg-white rounded-2xl shadow-card p-8">
              <div className="grid md:grid-cols-2 gap-8 items-center">
                <div>
                  <h3 className="text-2xl font-bold text-text-primary mb-6">多智能体协同系统</h3>
                  <p className="text-text-secondary mb-6">
                    通过中央仲裁智能体动态调度各类专业检测智能体，实现对图像、音频、视频、文本等多模态内容的深度分析与真伪鉴别。
                  </p>
                  <div className="space-y-4 mb-8">
                    <div className="flex items-center space-x-4">
                      <div className="w-12 h-12 bg-primary/10 rounded-xl flex items-center justify-center">
                        <i className="fas fa-eye text-primary"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">图像伪造检测</h4>
                        <p className="text-sm text-text-secondary">AI生成图像识别、PS痕迹检测</p>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4">
                      <div className="w-12 h-12 bg-secondary/10 rounded-xl flex items-center justify-center">
                        <i className="fas fa-microphone text-secondary"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">音频合成检测</h4>
                        <p className="text-sm text-text-secondary">语音克隆识别、音频拼接检测</p>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4">
                      <div className="w-12 h-12 bg-tertiary/10 rounded-xl flex items-center justify-center">
                        <i className="fas fa-video text-tertiary"></i>
                      </div>
                      <div>
                        <h4 className="font-semibold text-text-primary">视频篡改检测</h4>
                        <p className="text-sm text-text-secondary">深度伪造识别、AI换脸检测</p>
                      </div>
                    </div>
                  </div>
                  <Link to="/tech-adv" className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium inline-flex items-center`}>
                    了解更多技术细节
                    <i className="fas fa-arrow-right ml-2"></i>
                  </Link>
                </div>
                
                <div className="relative">
                  <div className="bg-gradient-to-br from-primary/5 to-secondary/5 rounded-2xl p-6">
                    <div className="relative h-64 bg-white rounded-xl shadow-sm flex items-center justify-center">
                      <div className="text-center">
                        <div className="w-16 h-16 bg-gradient-to-br from-primary to-secondary rounded-full flex items-center justify-center mx-auto mb-4 animate-pulse-glow">
                          <i className="fas fa-brain text-white text-2xl"></i>
                        </div>
                        <h4 className="font-bold text-text-primary mb-2">中央仲裁智能体</h4>
                        <p className="text-sm text-text-secondary">协调各专业智能体协同工作</p>
                      </div>
                      
                      {/* 智能体连接线条 */}
                      <div className="absolute top-4 left-4 w-0.5 h-16 bg-primary/30 transform rotate-45"></div>
                      <div className="absolute top-4 right-4 w-0.5 h-16 bg-secondary/30 transform -rotate-45"></div>
                      <div className="absolute bottom-4 left-4 w-0.5 h-16 bg-tertiary/30 transform -rotate-45"></div>
                      <div className="absolute bottom-4 right-4 w-0.5 h-16 bg-warning/30 transform rotate-45"></div>
                      
                      {/* 小智能体图标 */}
                      <div className="absolute top-2 left-2 w-8 h-8 bg-primary/10 rounded-lg flex items-center justify-center">
                        <i className="fas fa-eye text-primary text-sm"></i>
                      </div>
                      <div className="absolute top-2 right-2 w-8 h-8 bg-secondary/10 rounded-lg flex items-center justify-center">
                        <i className="fas fa-microphone text-secondary text-sm"></i>
                      </div>
                      <div className="absolute bottom-2 left-2 w-8 h-8 bg-tertiary/10 rounded-lg flex items-center justify-center">
                        <i className="fas fa-video text-tertiary text-sm"></i>
                      </div>
                      <div className="absolute bottom-2 right-2 w-8 h-8 bg-warning/10 rounded-lg flex items-center justify-center">
                        <i className="fas fa-file-alt text-warning text-sm"></i>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 用户案例展示 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">合作伙伴</h2>
              <p className="text-lg text-text-secondary">已为众多企业和机构提供专业的媒体真伪检测服务</p>
            </div>
            
            <div className="grid grid-cols-2 md:grid-cols-4 gap-8 items-center">
              <div className="text-center p-6 bg-bg-secondary rounded-xl hover:bg-gray-100 transition-colors">
                <div className="w-16 h-16 bg-gradient-to-br from-primary to-tertiary rounded-2xl flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-university text-white text-2xl"></i>
                </div>
                <h4 className="font-semibold text-text-primary">司法机构</h4>
                <p className="text-sm text-text-secondary mt-1">法院、检察院</p>
              </div>
              
              <div className="text-center p-6 bg-bg-secondary rounded-xl hover:bg-gray-100 transition-colors">
                <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-2xl flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-share-alt text-white text-2xl"></i>
                </div>
                <h4 className="font-semibold text-text-primary">社交平台</h4>
                <p className="text-sm text-text-secondary mt-1">内容审核系统</p>
              </div>
              
              <div className="text-center p-6 bg-bg-secondary rounded-xl hover:bg-gray-100 transition-colors">
                <div className="w-16 h-16 bg-gradient-to-br from-tertiary to-success rounded-2xl flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-shield-alt text-white text-2xl"></i>
                </div>
                <h4 className="font-semibold text-text-primary">金融企业</h4>
                <p className="text-sm text-text-secondary mt-1">反欺诈检测</p>
              </div>
              
              <div className="text-center p-6 bg-bg-secondary rounded-xl hover:bg-gray-100 transition-colors">
                <div className="w-16 h-16 bg-gradient-to-br from-warning to-danger rounded-2xl flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-camera text-white text-2xl"></i>
                </div>
                <h4 className="font-semibold text-text-primary">媒体机构</h4>
                <p className="text-sm text-text-secondary mt-1">新闻真实性验证</p>
              </div>
            </div>
          </div>
        </section>

        {/* 行动号召按钮区 */}
        <section className="py-16 bg-gradient-to-br from-primary to-secondary text-white">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <h2 className="text-3xl font-bold mb-6">开始您的媒体真伪检测之旅</h2>
            <p className="text-xl mb-8 opacity-90">
              无论是个人用户还是企业机构，DeepGuardian都能为您提供专业的检测服务
            </p>
            <div className="flex flex-col sm:flex-row gap-4 justify-center">
              <Link to="/free-detect" className="bg-white text-primary px-8 py-4 rounded-xl font-semibold text-lg shadow-lg hover:shadow-xl transition-all hover:-translate-y-1">
                <i className="fas fa-search mr-2"></i>
                立即免费检测
              </Link>
              <Link to="/enterprise-consult" className="border-2 border-white text-white px-8 py-4 rounded-xl font-semibold text-lg hover:bg-white hover:text-primary transition-all hover:-translate-y-1">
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

export default HomePage;

