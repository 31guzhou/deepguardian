

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

interface SolutionCategory {
  id: string;
  label: string;
  icon: string;
  dataCategory: string;
}

const SolutionPage: React.FC = () => {
  const navigate = useNavigate();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [activeSolutionCategory, setActiveSolutionCategory] = useState('judicial');

  const solutionCategories: SolutionCategory[] = [
    {
      id: 'judicial',
      label: '司法与执法机构',
      icon: 'fas fa-balance-scale',
      dataCategory: 'judicial'
    },
    {
      id: 'social-media',
      label: '社交媒体平台',
      icon: 'fas fa-share-alt',
      dataCategory: 'social_media'
    },
    {
      id: 'enterprise-risk',
      label: '企业安全与风控',
      icon: 'fas fa-shield-alt',
      dataCategory: 'enterprise_risk'
    }
  ];

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '解决方案 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  const handleSolutionTabClick = (category: string) => {
    setActiveSolutionCategory(category);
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
              <Link to="/home" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>首页</Link>
              <Link to="/free-detect" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>免费检测</Link>
              <Link to="/smart-consult" className={`text-text-secondary hover:text-primary py-1 ${styles.navLink}`}>智能咨询</Link>
              <Link to="/solution" className="text-primary font-medium border-b-2 border-primary py-1">解决方案</Link>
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
                <h1 className="text-3xl font-bold text-text-primary">解决方案</h1>
                <nav className="mt-2">
                  <ol className="flex items-center space-x-2 text-sm text-text-secondary">
                    <li><Link to="/home" className="hover:text-primary">首页</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li className="text-text-primary">解决方案</li>
                  </ol>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 解决方案分类导航 */}
        <section className="bg-white border-b border-border-light">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex flex-wrap gap-4 py-6">
              {solutionCategories.map((category) => (
                <button
                  key={category.id}
                  onClick={() => handleSolutionTabClick(category.dataCategory)}
                  className={`${styles.solutionTab} ${activeSolutionCategory === category.dataCategory ? 'active' : ''} px-6 py-3 rounded-xl font-medium text-sm lg:text-base`}
                >
                  <i className={`${category.icon} mr-2`}></i>
                  {category.label}
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* 解决方案详情区 */}
        <section className="py-12">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            
            {/* 司法与执法机构解决方案 */}
            <div className={`${styles.solutionContent} ${activeSolutionCategory === 'judicial' ? 'active' : ''}`}>
              <div className="bg-white rounded-2xl shadow-card p-8 mb-8">
                <div className="grid lg:grid-cols-2 gap-8 items-center">
                  <div>
                    <div className="w-16 h-16 bg-gradient-to-br from-danger to-warning rounded-2xl flex items-center justify-center mb-6">
                      <i className="fas fa-gavel text-white text-2xl"></i>
                    </div>
                    <h2 className="text-3xl font-bold text-text-primary mb-6">司法与执法机构解决方案</h2>
                    <p className="text-text-secondary mb-6">
                      为司法与执法机构提供具备法律效力的数字证据验证服务，辅助案件侦破和司法公正。
                    </p>
                    
                    <div className="space-y-4 mb-8">
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-danger/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-file-contract text-danger"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">法律效力报告</h3>
                          <p className="text-sm text-text-secondary">生成包含详细检测过程、结果、置信度、技术依据的专业报告</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-warning/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-history text-warning"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">合规流程记录</h3>
                          <p className="text-sm text-text-secondary">记录所有检测操作的时间、操作人员、参数等信息，确保可追溯</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-success/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-link text-success"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">证据链保存</h3>
                          <p className="text-sm text-text-secondary">对原始文件、检测数据、中间结果、最终报告进行加密存储备份</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-primary/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-users text-primary"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">专家复核支持</h3>
                          <p className="text-sm text-text-secondary">提供专家团队对检测结果进行人工复核和标注的接口</p>
                        </div>
                      </div>
                    </div>
                    
                    <div className="flex flex-col sm:flex-row gap-4">
                      <Link to="/judicial-detect" className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium inline-flex items-center justify-center`}>
                        <i className="fas fa-balance-scale mr-2"></i>
                        立即检测
                      </Link>
                      <Link to="/enterprise-consult" className={`${styles.btnSecondary} text-white px-6 py-3 rounded-lg font-medium inline-flex items-center justify-center`}>
                        <i className="fas fa-phone mr-2"></i>
                        联系咨询
                      </Link>
                    </div>
                  </div>
                  
                  <div className="relative">
                    <img src="https://s.coze.cn/image/IxY9HCyJkX8/" alt="司法机构工作场景" className="w-full h-auto rounded-2xl shadow-card" />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/20 to-transparent rounded-2xl"></div>
                  </div>
                </div>
              </div>
            </div>

            {/* 社交媒体平台解决方案 */}
            <div className={`${styles.solutionContent} ${activeSolutionCategory === 'social_media' ? 'active' : ''}`}>
              <div className="bg-white rounded-2xl shadow-card p-8 mb-8">
                <div className="grid lg:grid-cols-2 gap-8 items-center">
                  <div>
                    <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-2xl flex items-center justify-center mb-6">
                      <i className="fas fa-share-alt text-white text-2xl"></i>
                    </div>
                    <h2 className="text-3xl font-bold text-text-primary mb-6">社交媒体平台解决方案</h2>
                    <p className="text-text-secondary mb-6">
                      为社交媒体平台提供高效、可扩展的内容审核服务，应对虚假信息传播和监管要求。
                    </p>
                    
                    <div className="space-y-4 mb-8">
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-secondary/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-layer-group text-secondary"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">批量内容检测</h3>
                          <p className="text-sm text-text-secondary">支持海量用户生成内容的批量检测，大幅提升审核效率</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-warning/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-bolt text-warning"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">实时检测接口</h3>
                          <p className="text-sm text-text-secondary">低延迟的实时检测API，满足内容实时审核的需求</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-success/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-cogs text-success"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">多模态内容支持</h3>
                          <p className="text-sm text-text-secondary">全面支持图片、音频、视频、文本等多种媒体类型检测</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-primary/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-sliders-h text-primary"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">自定义检测参数</h3>
                          <p className="text-sm text-text-secondary">可根据平台需求自定义检测模型、阈值、报告详细程度</p>
                        </div>
                      </div>
                    </div>
                    
                    <div className="flex flex-col sm:flex-row gap-4">
                      <Link to="/api-doc" className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium inline-flex items-center justify-center`}>
                        <i className="fas fa-code mr-2"></i>
                        查看API文档
                      </Link>
                      <Link to="/enterprise-consult" className={`${styles.btnSecondary} text-white px-6 py-3 rounded-lg font-medium inline-flex items-center justify-center`}>
                        <i className="fas fa-phone mr-2"></i>
                        联系咨询
                      </Link>
                    </div>
                  </div>
                  
                  <div className="relative">
                    <img src="https://s.coze.cn/image/REcFAwcP5sk/" alt="社交媒体平台界面" className="w-full h-auto rounded-2xl shadow-card" />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/20 to-transparent rounded-2xl"></div>
                  </div>
                </div>
              </div>
            </div>

            {/* 企业安全与风控解决方案 */}
            <div className={`${styles.solutionContent} ${activeSolutionCategory === 'enterprise_risk' ? 'active' : ''}`}>
              <div className="bg-white rounded-2xl shadow-card p-8 mb-8">
                <div className="grid lg:grid-cols-2 gap-8 items-center">
                  <div>
                    <div className="w-16 h-16 bg-gradient-to-br from-tertiary to-success rounded-2xl flex items-center justify-center mb-6">
                      <i className="fas fa-shield-alt text-white text-2xl"></i>
                    </div>
                    <h2 className="text-3xl font-bold text-text-primary mb-6">企业安全与风控解决方案</h2>
                    <p className="text-text-secondary mb-6">
                      为企业提供全面的反欺诈检测服务，保护企业资产和声誉，防范各类数字欺诈风险。
                    </p>
                    
                    <div className="space-y-4 mb-8">
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-tertiary/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-user-secret text-tertiary"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">AI换脸诈骗检测</h3>
                          <p className="text-sm text-text-secondary">识别和防范AI换脸、语音克隆等新型欺诈手段</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-success/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-file-invoice text-success"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">文档伪造识别</h3>
                          <p className="text-sm text-text-secondary">检测伪造的合同、票据、证明文件等</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-warning/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-chart-line text-warning"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">保险反欺诈</h3>
                          <p className="text-sm text-text-secondary">识别虚假理赔、伪造医疗证明等保险欺诈行为</p>
                        </div>
                      </div>
                      
                      <div className="flex items-start space-x-4">
                        <div className="w-10 h-10 bg-primary/10 rounded-lg flex items-center justify-center mt-1">
                          <i className="fas fa-university text-primary"></i>
                        </div>
                        <div>
                          <h3 className="font-semibold text-text-primary mb-1">金融风控</h3>
                          <p className="text-sm text-text-secondary">防范金融诈骗、虚假交易、身份冒用等风险</p>
                        </div>
                      </div>
                    </div>
                    
                    <div className="flex flex-col sm:flex-row gap-4">
                      <Link to="/pricing" className={`${styles.btnPrimary} text-white px-6 py-3 rounded-lg font-medium inline-flex items-center justify-center`}>
                        <i className="fas fa-tag mr-2"></i>
                        查看定价方案
                      </Link>
                      <Link to="/enterprise-consult" className={`${styles.btnSecondary} text-white px-6 py-3 rounded-lg font-medium inline-flex items-center justify-center`}>
                        <i className="fas fa-phone mr-2"></i>
                        联系咨询
                      </Link>
                    </div>
                  </div>
                  
                  <div className="relative">
                    <img src="https://s.coze.cn/image/bUlKRtbv_kM/" alt="企业办公场景" className="w-full h-auto rounded-2xl shadow-card" />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/20 to-transparent rounded-2xl"></div>
                  </div>
                </div>
              </div>
            </div>

          </div>
        </section>
      </main>
    </div>
  );
};

export default SolutionPage;

