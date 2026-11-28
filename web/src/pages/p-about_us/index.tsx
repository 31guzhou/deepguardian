

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

const AboutUsPage: React.FC = () => {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isLoadingMoreNews, setIsLoadingMoreNews] = useState(false);
  const navigate = useNavigate();

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '关于我们 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 移动端菜单切换
  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  // 平滑滚动效果
  const handleSmoothScroll = (e: React.MouseEvent<HTMLAnchorElement>, targetId: string) => {
    e.preventDefault();
    const target = document.querySelector(targetId);
    if (target) {
      target.scrollIntoView({
        behavior: 'smooth',
        block: 'start'
      });
    }
  };

  // 新闻条目点击事件
  const handleNewsItemClick = (articleId: string) => {
    console.log('查看文章详情:', articleId);
    showArticleDetail(articleId);
  };

  // 加载更多按钮点击事件
  const handleLoadMoreNews = () => {
    console.log('加载更多新闻');
    setIsLoadingMoreNews(true);
    setTimeout(() => {
      setIsLoadingMoreNews(false);
    }, 2000);
  };

  // 社交媒体链接点击事件
  const handleSocialMediaClick = (e: React.MouseEvent<HTMLAnchorElement>, platform: string) => {
    e.preventDefault();
    console.log(`跳转到${platform}`);
  };

  // 文章详情显示函数
  const showArticleDetail = (articleId: string) => {
    const articles: Record<string, { title: string; content: string }> = {
      'news-001': {
        title: 'DeepGuardian 2.0版本发布：多智能体协同检测技术重大突破',
        content: '我们很高兴宣布DeepGuardian 2.0版本正式发布。多智能体协同检测能力上线，检测流程与证据可视化能力同步补齐...'
      },
      'news-002': {
        title: 'DeepGuardian与多家司法机构达成战略合作',
        content: '近日，DeepGuardian与多家省级司法机构正式签署战略合作协议。根据协议，我们将为司法系统提供专业的数字证据验证服务...'
      },
      'news-003': {
        title: 'AI生成内容检测：挑战与机遇并存的新领域',
        content: '随着ChatGPT、Midjourney等AI工具的普及，AI生成内容已渗透到我们生活的方方面面。这既带来了创作的便利，也引发了信息真实性的担忧...'
      },
      'news-004': {
        title: 'API接口全面升级：更快、更稳定、更智能',
        content: '为了更好地服务企业用户，我们对API接口进行了全面升级。新版本API在保持高准确率的同时，将响应时间缩短了40%...'
      }
    };

    const article = articles[articleId];
    if (article) {
      console.log('文章详情:', article);
      alert(`查看文章：${article.title}`);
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
              <Link to="/about-us" className="text-primary font-medium border-b-2 border-primary py-1">关于我们</Link>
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
        <section className="bg-white border-b border-border-light py-6">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-3xl font-bold text-text-primary">关于我们</h1>
                <nav className="mt-2">
                  <ol className="flex items-center space-x-2 text-sm text-text-secondary">
                    <li><Link to="/home" className={`hover:text-primary ${styles.navLink}`}>首页</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li className="text-text-primary">关于我们</li>
                  </ol>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 公司介绍 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">公司介绍</h2>
              <p className="text-lg text-text-secondary">专业的智能媒体真伪检测解决方案提供商</p>
            </div>
            
            <div className="grid md:grid-cols-2 gap-12 items-center">
              <div>
                <h3 className="text-2xl font-bold text-text-primary mb-6">我们的愿景与使命</h3>
                <p className="text-text-secondary mb-6 leading-relaxed">
                  DeepGuardian致力于成为数字媒体内容真伪鉴别的行业领导者，构建一个可信、安全的数字信息生态。我们通过AI驱动的多智能体协同作战，为司法、企业、社交媒体及普通用户提供高效、准确、权威的媒体内容真伪鉴别服务。
                </p>
                <p className="text-text-secondary mb-8 leading-relaxed">
                  在AI生成内容技术飞速发展的今天，虚假信息的传播已成为全球性挑战。我们的使命是通过技术创新，让每个人都能便捷地辨别信息真伪，维护数字世界的真实性和可信度。
                </p>
                
                <div className="grid grid-cols-3 gap-6">
                  <div className="text-center">
                    <div className="text-3xl font-bold text-primary mb-2">50万+</div>
                    <div className="text-sm text-text-secondary">检测次数</div>
                  </div>
                  <div className="text-center">
                    <div className="text-3xl font-bold text-secondary mb-2">多智能体</div>
                    <div className="text-sm text-text-secondary">协同检测能力上线</div>
                  </div>
                  <div className="text-center">
                    <div className="text-3xl font-bold text-tertiary mb-2">100+</div>
                    <div className="text-sm text-text-secondary">合作伙伴</div>
                  </div>
                </div>
              </div>
              
              <div className="relative">
                <div className="bg-gradient-to-br from-primary/5 to-secondary/5 rounded-2xl p-8">
                  <div className="relative h-80 bg-white rounded-xl shadow-card flex items-center justify-center">
                    <div className="text-center">
                      <div className="w-20 h-20 bg-gradient-to-br from-primary to-secondary rounded-full flex items-center justify-center mx-auto mb-6 animate-pulse-glow">
                        <i className="fas fa-shield-alt text-white text-3xl"></i>
                      </div>
                      <h4 className="text-xl font-bold text-text-primary mb-4">DeepGuardian</h4>
                      <p className="text-text-secondary mb-4">智能媒体真伪检测平台</p>
                      <div className="flex justify-center space-x-4">
                        <div className="w-12 h-12 bg-primary/10 rounded-xl flex items-center justify-center">
                          <i className="fas fa-eye text-primary"></i>
                        </div>
                        <div className="w-12 h-12 bg-secondary/10 rounded-xl flex items-center justify-center">
                          <i className="fas fa-microphone text-secondary"></i>
                        </div>
                        <div className="w-12 h-12 bg-tertiary/10 rounded-xl flex items-center justify-center">
                          <i className="fas fa-video text-tertiary"></i>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 技术影响力 */}
        <section className="py-16 bg-bg-secondary">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">技术影响力</h2>
              <p className="text-lg text-text-secondary">持续创新，引领行业发展</p>
            </div>
            
            <div className="grid md:grid-cols-3 gap-8">
              {/* 发表论文 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover}`}>
                <div className="w-16 h-16 bg-gradient-to-br from-primary to-tertiary rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-graduation-cap text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">学术研究</h3>
                <p className="text-text-secondary mb-6">在顶级学术会议和期刊发表多篇论文，技术实力得到学术界认可。</p>
                <ul className="space-y-3">
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-file-alt text-primary mt-1"></i>
                    <span className="text-sm text-text-secondary">ICML 2024 - 多模态伪造检测算法</span>
                  </li>
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-file-alt text-primary mt-1"></i>
                    <span className="text-sm text-text-secondary">CVPR 2024 - 深度伪造识别技术</span>
                  </li>
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-file-alt text-primary mt-1"></i>
                    <span className="text-sm text-text-secondary">Nature Machine Intelligence - AI内容检测</span>
                  </li>
                </ul>
              </div>
              
              {/* 开源项目 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover}`}>
                <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-2xl flex items-center justify-center mb-6">
                  <i className="fab fa-github text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">开源贡献</h3>
                <p className="text-text-secondary mb-6">积极参与开源社区，贡献高质量的AI检测工具和算法库。</p>
                <ul className="space-y-3">
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-code-branch text-secondary mt-1"></i>
                    <span className="text-sm text-text-secondary">DeepFakeDetector - 开源检测工具</span>
                  </li>
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-code-branch text-secondary mt-1"></i>
                    <span className="text-sm text-text-secondary">MediaForensics - 媒体取证库</span>
                  </li>
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-code-branch text-secondary mt-1"></i>
                    <span className="text-sm text-text-secondary">AIGC-Detector - AI生成内容检测</span>
                  </li>
                </ul>
              </div>
              
              {/* 专利与标准 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover}`}>
                <div className="w-16 h-16 bg-gradient-to-br from-tertiary to-success rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-lightbulb text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">专利与标准</h3>
                <p className="text-text-secondary mb-6">拥有多项核心技术专利，参与制定行业标准和规范。</p>
                <ul className="space-y-3">
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-certificate text-tertiary mt-1"></i>
                    <span className="text-sm text-text-secondary">20+ 项技术发明专利</span>
                  </li>
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-certificate text-tertiary mt-1"></i>
                    <span className="text-sm text-text-secondary">参与制定行业检测标准</span>
                  </li>
                  <li className="flex items-start space-x-3">
                    <i className="fas fa-certificate text-tertiary mt-1"></i>
                    <span className="text-sm text-text-secondary">获得多项行业认证</span>
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </section>

        {/* 新闻动态/博客 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">新闻动态</h2>
              <p className="text-lg text-text-secondary">了解最新技术发展和公司动态</p>
            </div>
            
            <div className="space-y-6">
              {/* 新闻条目1 */}
              <article 
                onClick={() => handleNewsItemClick('news-001')}
                className={`bg-white rounded-2xl shadow-card p-8 ${styles.articleCard} cursor-pointer`}
              >
                <div className="grid md:grid-cols-4 gap-8 items-center">
                  <div className="md:col-span-3">
                    <div className="flex items-center space-x-4 mb-4">
                      <span className="text-sm text-primary font-medium">技术前沿</span>
                      <span className="text-sm text-text-secondary">2024年12月15日</span>
                    </div>
                    <h3 className="text-xl font-bold text-text-primary mb-3">DeepGuardian 2.0版本发布：多智能体协同检测技术重大突破</h3>
                    <p className="text-text-secondary mb-4">
                      我们很高兴宣布DeepGuardian 2.0版本正式发布。多智能体协同检测能力上线，检测流程与证据可视化能力同步补齐。该能力将为司法、企业和普通用户提供更可核查的媒体真伪检测服务...
                    </p>
                    <div className="flex items-center text-primary hover:text-primary/80">
                      <span className="font-medium">阅读更多</span>
                      <i className="fas fa-arrow-right ml-2"></i>
                    </div>
                  </div>
                  <div className="md:col-span-1">
                    <img src="https://s.coze.cn/image/JIOpIKzCT2A/" alt="技术突破新闻配图" className="w-full h-32 object-cover rounded-xl" />
                  </div>
                </div>
              </article>
              
              {/* 新闻条目2 */}
              <article 
                onClick={() => handleNewsItemClick('news-002')}
                className={`bg-white rounded-2xl shadow-card p-8 ${styles.articleCard} cursor-pointer`}
              >
                <div className="grid md:grid-cols-4 gap-8 items-center">
                  <div className="md:col-span-3">
                    <div className="flex items-center space-x-4 mb-4">
                      <span className="text-sm text-secondary font-medium">公司动态</span>
                      <span className="text-sm text-text-secondary">2024年12月10日</span>
                    </div>
                    <h3 className="text-xl font-bold text-text-primary mb-3">DeepGuardian与多家司法机构达成战略合作</h3>
                    <p className="text-text-secondary mb-4">
                      近日，DeepGuardian与多家省级司法机构正式签署战略合作协议。根据协议，我们将为司法系统提供专业的数字证据验证服务，助力司法公正。此次合作标志着DeepGuardian的技术实力和服务质量得到了权威机构的认可...
                    </p>
                    <div className="flex items-center text-primary hover:text-primary/80">
                      <span className="font-medium">阅读更多</span>
                      <i className="fas fa-arrow-right ml-2"></i>
                    </div>
                  </div>
                  <div className="md:col-span-1">
                    <img src="https://s.coze.cn/image/z8skLu0XDIQ/" alt="战略合作新闻配图" className="w-full h-32 object-cover rounded-xl" />
                  </div>
                </div>
              </article>
              
              {/* 新闻条目3 */}
              <article 
                onClick={() => handleNewsItemClick('news-003')}
                className={`bg-white rounded-2xl shadow-card p-8 ${styles.articleCard} cursor-pointer`}
              >
                <div className="grid md:grid-cols-4 gap-8 items-center">
                  <div className="md:col-span-3">
                    <div className="flex items-center space-x-4 mb-4">
                      <span className="text-sm text-tertiary font-medium">行业洞察</span>
                      <span className="text-sm text-text-secondary">2024年12月5日</span>
                    </div>
                    <h3 className="text-xl font-bold text-text-primary mb-3">AI生成内容检测：挑战与机遇并存的新领域</h3>
                    <p className="text-text-secondary mb-4">
                      随着ChatGPT、Midjourney等AI工具的普及，AI生成内容已渗透到我们生活的方方面面。这既带来了创作的便利，也引发了信息真实性的担忧。本文将深入分析AI生成内容检测领域的技术挑战、市场需求以及未来发展趋势...
                    </p>
                    <div className="flex items-center text-primary hover:text-primary/80">
                      <span className="font-medium">阅读更多</span>
                      <i className="fas fa-arrow-right ml-2"></i>
                    </div>
                  </div>
                  <div className="md:col-span-1">
                    <img src="https://s.coze.cn/image/OK40EoFdXkg/" alt="AI生成内容新闻配图" className="w-full h-32 object-cover rounded-xl" />
                  </div>
                </div>
              </article>
              
              {/* 新闻条目4 */}
              <article 
                onClick={() => handleNewsItemClick('news-004')}
                className={`bg-white rounded-2xl shadow-card p-8 ${styles.articleCard} cursor-pointer`}
              >
                <div className="grid md:grid-cols-4 gap-8 items-center">
                  <div className="md:col-span-3">
                    <div className="flex items-center space-x-4 mb-4">
                      <span className="text-sm text-warning font-medium">产品更新</span>
                      <span className="text-sm text-text-secondary">2024年11月28日</span>
                    </div>
                    <h3 className="text-xl font-bold text-text-primary mb-3">API接口全面升级：更快、更稳定、更智能</h3>
                    <p className="text-text-secondary mb-4">
                      为了更好地服务企业用户，我们对API接口进行了全面升级。新版本API在保持高准确率的同时，将响应时间缩短了40%，并增加了批量检测、实时回调等功能。现在，企业用户可以更高效地集成我们的检测服务...
                    </p>
                    <div className="flex items-center text-primary hover:text-primary/80">
                      <span className="font-medium">阅读更多</span>
                      <i className="fas fa-arrow-right ml-2"></i>
                    </div>
                  </div>
                  <div className="md:col-span-1">
                    <img src="https://s.coze.cn/image/-ao1mw6ta3M/" alt="API升级新闻配图" className="w-full h-32 object-cover rounded-xl" />
                  </div>
                </div>
              </article>
            </div>
            
            {/* 加载更多按钮 */}
            <div className="text-center mt-12">
              <button 
                onClick={handleLoadMoreNews}
                className={`${styles.btnPrimary} text-white px-8 py-3 rounded-lg font-medium`}
                disabled={isLoadingMoreNews}
              >
                {isLoadingMoreNews ? (
                  <>
                    <i className="fas fa-spinner fa-spin mr-2"></i>
                    加载中...
                  </>
                ) : (
                  <>
                    <i className="fas fa-plus mr-2"></i>
                    加载更多新闻
                  </>
                )}
              </button>
            </div>
          </div>
        </section>

        {/* 联系方式 */}
        <section className="py-16 bg-gradient-to-br from-primary to-secondary text-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold mb-4">联系我们</h2>
              <p className="text-xl opacity-90">如有任何问题或合作意向，欢迎与我们联系</p>
            </div>
            
            <div className="grid md:grid-cols-3 gap-8">
              {/* 公司地址 */}
              <div className="text-center">
                <div className="w-16 h-16 bg-white/20 rounded-2xl flex items-center justify-center mx-auto mb-6">
                  <i className="fas fa-map-marker-alt text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold mb-4">公司地址</h3>
                <p className="opacity-90 mb-4">北京市海淀区中关村软件园</p>
                <p className="opacity-90">创新大厦A座1501室</p>
              </div>
              
              {/* 联系电话 */}
              <div className="text-center">
                <div className="w-16 h-16 bg-white/20 rounded-2xl flex items-center justify-center mx-auto mb-6">
                  <i className="fas fa-phone text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold mb-4">联系电话</h3>
                <p className="opacity-90 mb-2">400-888-9999</p>
                <p className="opacity-90">工作时间：周一至周五 9:00-18:00</p>
              </div>
              
              {/* 邮箱地址 */}
              <div className="text-center">
                <div className="w-16 h-16 bg-white/20 rounded-2xl flex items-center justify-center mx-auto mb-6">
                  <i className="fas fa-envelope text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold mb-4">邮箱地址</h3>
                <p className="opacity-90 mb-2">contact@deepguardian.com</p>
                <p className="opacity-90">support@deepguardian.com</p>
              </div>
            </div>
            
            {/* 社交媒体 */}
            <div className="mt-12 text-center">
              <h3 className="text-xl font-bold mb-6">关注我们</h3>
              <div className="flex justify-center space-x-6">
                <a 
                  href="#" 
                  onClick={(e) => handleSocialMediaClick(e, '微博')}
                  className="w-12 h-12 bg-white/20 rounded-full flex items-center justify-center hover:bg-white/30 transition-colors"
                >
                  <i className="fab fa-weibo text-white text-xl"></i>
                </a>
                <a 
                  href="#" 
                  onClick={(e) => handleSocialMediaClick(e, '微信')}
                  className="w-12 h-12 bg-white/20 rounded-full flex items-center justify-center hover:bg-white/30 transition-colors"
                >
                  <i className="fab fa-weixin text-white text-xl"></i>
                </a>
                <a 
                  href="#" 
                  onClick={(e) => handleSocialMediaClick(e, 'GitHub')}
                  className="w-12 h-12 bg-white/20 rounded-full flex items-center justify-center hover:bg-white/30 transition-colors"
                >
                  <i className="fab fa-github text-white text-xl"></i>
                </a>
                <a 
                  href="#" 
                  onClick={(e) => handleSocialMediaClick(e, 'LinkedIn')}
                  className="w-12 h-12 bg-white/20 rounded-full flex items-center justify-center hover:bg-white/30 transition-colors"
                >
                  <i className="fab fa-linkedin text-white text-xl"></i>
                </a>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
};

export default AboutUsPage;

