

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

const TechAdvPage: React.FC = () => {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const originalTitle = document.title;
    document.title = '技术优势 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  const handleSearchClick = () => {
    console.log('搜索功能');
  };

  const handlePaperLinkClick = (e: React.MouseEvent, paperTitle: string) => {
    e.preventDefault();
    console.log(`查看论文：${paperTitle}`);
  };

  const handleTableHeaderClick = (columnIndex: number) => {
    const table = document.querySelector('table') as HTMLTableElement;
    if (!table) return;

    const tbody = table.querySelector('tbody');
    if (!tbody) return;

    const rows = Array.from(tbody.querySelectorAll('tr'));
    
    rows.sort((a, b) => {
      const aValue = a.cells[columnIndex].textContent?.trim() || '';
      const bValue = b.cells[columnIndex].textContent?.trim() || '';
      
      // 尝试数值比较
      const aNum = parseFloat(aValue.replace(/[^0-9.]/g, ''));
      const bNum = parseFloat(bValue.replace(/[^0-9.]/g, ''));
      
      if (!isNaN(aNum) && !isNaN(bNum)) {
        return aNum - bNum;
      }
      
      // 字符串比较
      return aValue.localeCompare(bValue);
    });
    
    // 重新排列行
    rows.forEach(row => tbody.appendChild(row));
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
              <Link to="/tech-adv" className="text-primary font-medium border-b-2 border-primary py-1">技术优势</Link>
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
        <section className="bg-white border-b border-border-light py-6">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-3xl font-bold text-text-primary">技术优势</h1>
                <nav className="mt-2">
                  <ol className="flex items-center space-x-2 text-sm text-text-secondary">
                    <li><Link to="/home" className={`hover:text-primary ${styles.navLink}`}>首页</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li className="text-text-primary">技术优势</li>
                  </ol>
                </nav>
              </div>
            </div>
          </div>
        </section>

        {/* 多智能体系统架构图 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">多智能体协同系统架构</h2>
              <p className="text-lg text-text-secondary">中央仲裁智能体协调各专业检测智能体，实现高效准确的媒体真伪检测</p>
            </div>
            
            <div className="bg-gradient-to-br from-primary/5 to-secondary/5 rounded-2xl shadow-card p-8">
              <div className="relative h-96 max-w-4xl mx-auto">
                {/* 中央仲裁智能体 */}
                <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2">
                  <div className="w-32 h-32 bg-gradient-to-br from-primary to-secondary rounded-full flex flex-col items-center justify-center text-white shadow-glow animate-pulse-glow">
                    <i className="fas fa-brain text-4xl mb-2"></i>
                    <span className="text-sm font-bold text-center">中央仲裁智能体</span>
                  </div>
                </div>
                
                {/* 专业检测智能体 */}
                <div className="absolute top-8 left-8">
                  <div className="w-24 h-24 bg-gradient-to-br from-primary to-tertiary rounded-2xl flex flex-col items-center justify-center text-white shadow-card">
                    <i className="fas fa-eye text-2xl mb-1"></i>
                    <span className="text-xs font-medium text-center">图像伪造检测智能体</span>
                  </div>
                </div>
                
                <div className="absolute top-8 right-8">
                  <div className="w-24 h-24 bg-gradient-to-br from-secondary to-warning rounded-2xl flex flex-col items-center justify-center text-white shadow-card">
                    <i className="fas fa-microphone text-2xl mb-1"></i>
                    <span className="text-xs font-medium text-center">音频合成检测智能体</span>
                  </div>
                </div>
                
                <div className="absolute bottom-8 left-8">
                  <div className="w-24 h-24 bg-gradient-to-br from-tertiary to-success rounded-2xl flex flex-col items-center justify-center text-white shadow-card">
                    <i className="fas fa-video text-2xl mb-1"></i>
                    <span className="text-xs font-medium text-center">视频篡改检测智能体</span>
                  </div>
                </div>
                
                <div className="absolute bottom-8 right-8">
                  <div className="w-24 h-24 bg-gradient-to-br from-warning to-danger rounded-2xl flex flex-col items-center justify-center text-white shadow-card">
                    <i className="fas fa-file-alt text-2xl mb-1"></i>
                    <span className="text-xs font-medium text-center">文本生成识别智能体</span>
                  </div>
                </div>
                
                <div className="absolute top-1/2 right-1/4 transform -translate-y-1/2">
                  <div className="w-20 h-20 bg-gradient-to-br from-danger to-primary rounded-xl flex flex-col items-center justify-center text-white shadow-card">
                    <i className="fas fa-shield-alt text-xl mb-1"></i>
                    <span className="text-xs font-medium text-center">深度伪造检测智能体</span>
                  </div>
                </div>
                
                {/* 连接线 */}
                <svg className="absolute inset-0 w-full h-full pointer-events-none">
                  {/* 中央到图像智能体 */}
                  <line x1="50%" y1="50%" x2="15%" y2="15%" stroke="#3B82F6" strokeWidth="2" strokeDasharray="5,5" opacity="0.6"></line>
                  {/* 中央到音频智能体 */}
                  <line x1="50%" y1="50%" x2="85%" y2="15%" stroke="#8B5CF6" strokeWidth="2" strokeDasharray="5,5" opacity="0.6"></line>
                  {/* 中央到视频智能体 */}
                  <line x1="50%" y1="50%" x2="15%" y2="85%" stroke="#06B6D4" strokeWidth="2" strokeDasharray="5,5" opacity="0.6"></line>
                  {/* 中央到文本智能体 */}
                  <line x1="50%" y1="50%" x2="85%" y2="85%" stroke="#F59E0B" strokeWidth="2" strokeDasharray="5,5" opacity="0.6"></line>
                  {/* 中央到深度伪造智能体 */}
                  <line x1="50%" y1="50%" x2="75%" y2="50%" stroke="#EF4444" strokeWidth="2" strokeDasharray="5,5" opacity="0.6"></line>
                </svg>
                
                {/* 数据流箭头 */}
                <div className="absolute top-1/2 left-4 transform -translate-y-1/2">
                  <div className="flex items-center space-x-2 text-text-secondary">
                    <i className="fas fa-arrow-right"></i>
                    <span className="text-sm">用户输入</span>
                  </div>
                </div>
                
                <div className="absolute top-1/2 right-4 transform -translate-y-1/2">
                  <div className="flex items-center space-x-2 text-text-secondary">
                    <span className="text-sm">检测结果</span>
                    <i className="fas fa-arrow-left"></i>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 检测流程演示 */}
        <section className="py-16 bg-bg-secondary">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">检测流程演示</h2>
              <p className="text-lg text-text-secondary">从内容上传到报告生成的完整检测流程</p>
            </div>
            
            <div className="grid md:grid-cols-5 gap-6">
              {/* 步骤1：内容上传 */}
              <div className={`bg-white rounded-2xl shadow-card p-6 text-center ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.1s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-primary to-tertiary rounded-full flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-upload text-white text-2xl"></i>
                </div>
                <h3 className="text-lg font-bold text-text-primary mb-2">内容上传</h3>
                <p className="text-sm text-text-secondary">用户上传图片、音频、视频或文本内容</p>
                <div className="mt-4 text-xs text-text-secondary">
                  <div className="flex items-center justify-center space-x-1">
                    <div className="w-2 h-2 bg-primary rounded-full"></div>
                    <span>多格式支持</span>
                  </div>
                  <div className="flex items-center justify-center space-x-1 mt-1">
                    <div className="w-2 h-2 bg-primary rounded-full"></div>
                    <span>批量上传</span>
                  </div>
                </div>
              </div>
              
              {/* 步骤2：智能体调度 */}
              <div className={`bg-white rounded-2xl shadow-card p-6 text-center ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.2s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-full flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-tasks text-white text-2xl"></i>
                </div>
                <h3 className="text-lg font-bold text-text-primary mb-2">智能体调度</h3>
                <p className="text-sm text-text-secondary">中央仲裁智能体分析内容类型并调度相应的专业智能体</p>
                <div className="mt-4 text-xs text-text-secondary">
                  <div className="flex items-center justify-center space-x-1">
                    <div className="w-2 h-2 bg-secondary rounded-full"></div>
                    <span>智能分配</span>
                  </div>
                  <div className="flex items-center justify-center space-x-1 mt-1">
                    <div className="w-2 h-2 bg-secondary rounded-full"></div>
                    <span>负载均衡</span>
                  </div>
                </div>
              </div>
              
              {/* 步骤3：多维度检测 */}
              <div className={`bg-white rounded-2xl shadow-card p-6 text-center ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.3s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-tertiary to-success rounded-full flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-search-plus text-white text-2xl"></i>
                </div>
                <h3 className="text-lg font-bold text-text-primary mb-2">多维度检测</h3>
                <p className="text-sm text-text-secondary">各专业智能体从不同维度进行深度分析和检测</p>
                <div className="mt-4 text-xs text-text-secondary">
                  <div className="flex items-center justify-center space-x-1">
                    <div className="w-2 h-2 bg-tertiary rounded-full"></div>
                    <span>多模态分析</span>
                  </div>
                  <div className="flex items-center justify-center space-x-1 mt-1">
                    <div className="w-2 h-2 bg-tertiary rounded-full"></div>
                    <span>深度特征提取</span>
                  </div>
                </div>
              </div>
              
              {/* 步骤4：结果整合 */}
              <div className={`bg-white rounded-2xl shadow-card p-6 text-center ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.4s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-warning to-danger rounded-full flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-layer-group text-white text-2xl"></i>
                </div>
                <h3 className="text-lg font-bold text-text-primary mb-2">结果整合</h3>
                <p className="text-sm text-text-secondary">中央仲裁智能体整合各智能体结果，进行综合判断</p>
                <div className="mt-4 text-xs text-text-secondary">
                  <div className="flex items-center justify-center space-x-1">
                    <div className="w-2 h-2 bg-warning rounded-full"></div>
                    <span>交叉验证</span>
                  </div>
                  <div className="flex items-center justify-center space-x-1 mt-1">
                    <div className="w-2 h-2 bg-warning rounded-full"></div>
                    <span>置信度计算</span>
                  </div>
                </div>
              </div>
              
              {/* 步骤5：报告生成 */}
              <div className={`bg-white rounded-2xl shadow-card p-6 text-center ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.5s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-success to-primary rounded-full flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-file-alt text-white text-2xl"></i>
                </div>
                <h3 className="text-lg font-bold text-text-primary mb-2">报告生成</h3>
                <p className="text-sm text-text-secondary">生成详细的检测报告，提供专业的分析和建议</p>
                <div className="mt-4 text-xs text-text-secondary">
                  <div className="flex items-center justify-center space-x-1">
                    <div className="w-2 h-2 bg-success rounded-full"></div>
                    <span>多版本报告</span>
                  </div>
                  <div className="flex items-center justify-center space-x-1 mt-1">
                    <div className="w-2 h-2 bg-success rounded-full"></div>
                    <span>可视化展示</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 技术参数对比 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">技术参数对比</h2>
              <p className="text-lg text-text-secondary">DeepGuardian与传统方法及竞品的技术优势对比</p>
            </div>
            
            <div className="bg-white rounded-2xl shadow-card overflow-hidden">
              <table className="w-full">
                <thead className="bg-bg-secondary">
                  <tr>
                    <th 
                      className="px-6 py-4 text-left text-sm font-semibold text-text-primary cursor-pointer"
                      onClick={() => handleTableHeaderClick(0)}
                    >
                      技术指标
                    </th>
                    <th 
                      className="px-6 py-4 text-left text-sm font-semibold text-text-primary cursor-pointer"
                      onClick={() => handleTableHeaderClick(1)}
                    >
                      DeepGuardian
                    </th>
                    <th 
                      className="px-6 py-4 text-left text-sm font-semibold text-text-primary cursor-pointer"
                      onClick={() => handleTableHeaderClick(2)}
                    >
                      传统方法
                    </th>
                    <th 
                      className="px-6 py-4 text-left text-sm font-semibold text-text-primary cursor-pointer"
                      onClick={() => handleTableHeaderClick(3)}
                    >
                      竞品平均
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-light">
                  <tr className={styles.tableRow}>
                    <td className="px-6 py-4 text-sm text-text-primary font-medium">检测准确率</td>
                    <td className="px-6 py-4 text-sm">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-success">98.5%</span>
                        <span className="text-xs text-text-secondary">（文档值，未在 DG 环境实测）</span>
                        <i className="fas fa-trophy text-warning"></i>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-text-secondary">75-85%</td>
                    <td className="px-6 py-4 text-sm text-text-secondary">88-92%</td>
                  </tr>
                  <tr className={styles.tableRow}>
                    <td className="px-6 py-4 text-sm text-text-primary font-medium">平均检测时间</td>
                    <td className="px-6 py-4 text-sm">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-success">2-5秒</span>
                        <i className="fas fa-trophy text-warning"></i>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-text-secondary">30-60秒</td>
                    <td className="px-6 py-4 text-sm text-text-secondary">8-15秒</td>
                  </tr>
                  <tr className={styles.tableRow}>
                    <td className="px-6 py-4 text-sm text-text-primary font-medium">支持格式类型</td>
                    <td className="px-6 py-4 text-sm">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-success">图片、音频、视频、文本</span>
                        <i className="fas fa-trophy text-warning"></i>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-text-secondary">单一或有限类型</td>
                    <td className="px-6 py-4 text-sm text-text-secondary">2-3种类型</td>
                  </tr>
                  <tr className={styles.tableRow}>
                    <td className="px-6 py-4 text-sm text-text-primary font-medium">批量处理能力</td>
                    <td className="px-6 py-4 text-sm">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-success">1000+ 并发</span>
                        <i className="fas fa-trophy text-warning"></i>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-text-secondary">10-50 并发</td>
                    <td className="px-6 py-4 text-sm text-text-secondary">100-300 并发</td>
                  </tr>
                  <tr className={styles.tableRow}>
                    <td className="px-6 py-4 text-sm text-text-primary font-medium">深度伪造检测</td>
                    <td className="px-6 py-4 text-sm">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-success">专业算法</span>
                        <i className="fas fa-trophy text-warning"></i>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-text-secondary">基本支持</td>
                    <td className="px-6 py-4 text-sm text-text-secondary">部分支持</td>
                  </tr>
                  <tr className={styles.tableRow}>
                    <td className="px-6 py-4 text-sm text-text-primary font-medium">API响应时间</td>
                    <td className="px-6 py-4 text-sm">
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-success">&lt;1秒</span>
                        <i className="fas fa-trophy text-warning"></i>
                      </div>
                    </td>
                    <td className="px-6 py-4 text-sm text-text-secondary">5-10秒</td>
                    <td className="px-6 py-4 text-sm text-text-secondary">2-4秒</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>

        {/* 核心算法介绍 */}
        <section className="py-16 bg-bg-secondary">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">核心算法介绍</h2>
              <p className="text-lg text-text-secondary">先进的AI算法驱动，确保检测的准确性和可靠性</p>
            </div>
            
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
              {/* 图像伪造检测算法 */}
              <div className={`${styles.algorithmCard} rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.1s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-primary to-tertiary rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-eye text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">图像伪造检测算法</h3>
                <p className="text-text-secondary mb-6">
                  基于深度学习的多尺度特征融合网络，能够识别GAN生成图像、PS篡改痕迹、图像拼接等伪造手段。
                </p>
                <div className="space-y-3">
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">GAN生成图像识别</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">PS篡改痕迹检测</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">图像拼接识别</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">元数据分析</span>
                  </div>
                </div>
              </div>
              
              {/* 音频合成检测算法 */}
              <div className={`${styles.algorithmCard} rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.2s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-microphone text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">音频合成检测算法</h3>
                <p className="text-text-secondary mb-6">
                  结合声纹识别、频谱分析和深度学习技术，能够有效检测语音克隆、音频拼接、变声处理等伪造手段。
                </p>
                <div className="space-y-3">
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">语音克隆识别</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">音频拼接检测</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">变声处理识别</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">背景噪音分析</span>
                  </div>
                </div>
              </div>
              
              {/* 视频篡改检测算法 */}
              <div className={`${styles.algorithmCard} rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.3s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-tertiary to-success rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-video text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">视频篡改检测算法</h3>
                <p className="text-text-secondary mb-6">
                  基于帧间一致性分析、人脸关键点追踪和唇语同步检测，专门针对深度伪造视频进行精准识别。
                </p>
                <div className="space-y-3">
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">帧间一致性分析</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">人脸关键点追踪</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">唇语同步检测</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">AI换脸识别</span>
                  </div>
                </div>
              </div>
              
              {/* 文本生成识别算法 */}
              <div className={`${styles.algorithmCard} rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.4s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-warning to-danger rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-file-alt text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">文本生成识别算法</h3>
                <p className="text-text-secondary mb-6">
                  结合语言模型特征分析、文本相似度计算和事实核查技术，能够识别AI生成文本和虚假信息。
                </p>
                <div className="space-y-3">
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">GPT生成文本识别</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">文本相似度分析</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">事实核查</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">抄袭检测</span>
                  </div>
                </div>
              </div>
              
              {/* 多模态融合算法 */}
              <div className={`${styles.algorithmCard} rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.5s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-success to-primary rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-layer-group text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">多模态融合算法</h3>
                <p className="text-text-secondary mb-6">
                  基于注意力机制的多模态融合网络，能够综合分析图像、音频、视频和文本信息，提供更全面的检测结果。
                </p>
                <div className="space-y-3">
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">跨模态特征融合</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">注意力机制</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">多源信息整合</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">上下文理解</span>
                  </div>
                </div>
              </div>
              
              {/* 实时推理优化算法 */}
              <div className={`${styles.algorithmCard} rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.6s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-danger to-secondary rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-bolt text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">实时推理优化算法</h3>
                <p className="text-text-secondary mb-6">
                  结合模型量化、剪枝和硬件加速技术，在保证检测精度的同时，大幅提升推理速度，满足实时检测需求。
                </p>
                <div className="space-y-3">
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">模型量化压缩</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">神经网络剪枝</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">硬件加速优化</span>
                  </div>
                  <div className="flex items-center space-x-3">
                    <div className="w-3 h-3 bg-success rounded-full"></div>
                    <span className="text-sm text-text-secondary">动态批处理</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 技术成果展示 */}
        <section className="py-16 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-bold text-text-primary mb-4">技术成果展示</h2>
              <p className="text-lg text-text-secondary">在学术研究和技术创新方面的成果</p>
            </div>
            
            <div className="grid md:grid-cols-3 gap-8">
              {/* 学术论文 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.1s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-primary to-tertiary rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-graduation-cap text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">学术论文</h3>
                <p className="text-text-secondary mb-6">在顶级学术会议和期刊上发表的研究成果</p>
                <div className="space-y-4">
                  <div className="border-l-4 border-primary pl-4">
                    <h4 className="font-semibold text-text-primary text-sm">ICCV 2023</h4>
                    <p className="text-xs text-text-secondary mt-1">多模态深度伪造检测的注意力机制研究</p>
                    <a 
                      href="#" 
                      onClick={(e) => handlePaperLinkClick(e, 'ICCV 2023论文：多模态深度伪造检测的注意力机制研究')}
                      className="text-xs text-primary hover:underline mt-1 inline-block"
                    >
                      查看论文 →
                    </a>
                  </div>
                  <div className="border-l-4 border-secondary pl-4">
                    <h4 className="font-semibold text-text-primary text-sm">CVPR 2023</h4>
                    <p className="text-xs text-text-secondary mt-1">基于GAN的图像伪造检测技术综述</p>
                    <a 
                      href="#" 
                      onClick={(e) => handlePaperLinkClick(e, 'CVPR 2023论文：基于GAN的图像伪造检测技术综述')}
                      className="text-xs text-primary hover:underline mt-1 inline-block"
                    >
                      查看论文 →
                    </a>
                  </div>
                  <div className="border-l-4 border-tertiary pl-4">
                    <h4 className="font-semibold text-text-primary text-sm">Nature Machine Intelligence</h4>
                    <p className="text-xs text-text-secondary mt-1">智能媒体真伪检测的挑战与解决方案</p>
                    <a 
                      href="#" 
                      onClick={(e) => handlePaperLinkClick(e, 'Nature Machine Intelligence论文：智能媒体真伪检测的挑战与解决方案')}
                      className="text-xs text-primary hover:underline mt-1 inline-block"
                    >
                      查看论文 →
                    </a>
                  </div>
                </div>
              </div>
              
              {/* 专利技术 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.2s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-secondary to-warning rounded-2xl flex items-center justify-center mb-6">
                  <i className="fas fa-lightbulb text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">专利技术</h3>
                <p className="text-text-secondary mb-6">已授权发明专利（专利号按原文保留，待法务核对）</p>
                <div className="space-y-4">
                  <div className="flex items-start space-x-3">
                    <div className="w-2 h-2 bg-success rounded-full mt-2 flex-shrink-0"></div>
                    <div>
                      <h4 className="font-semibold text-text-primary text-sm">多智能体协同检测系统</h4>
                      <p className="text-xs text-text-secondary mt-1">专利号：ZL202310787890.4</p>
                    </div>
                  </div>
                  <div className="flex items-start space-x-3">
                    <div className="w-2 h-2 bg-success rounded-full mt-2 flex-shrink-0"></div>
                    <div>
                      <h4 className="font-semibold text-text-primary text-sm">深度伪造视频检测算法</h4>
                      <p className="text-xs text-text-secondary mt-1">专利号：ZL201811198057.1</p>
                    </div>
                  </div>
                </div>
              </div>
              
              {/* 开源项目 */}
              <div className={`bg-white rounded-2xl shadow-card p-8 ${styles.cardHover} animate-slide-up`} style={{animationDelay: '0.3s'}}>
                <div className="w-16 h-16 bg-gradient-to-br from-tertiary to-success rounded-2xl flex items-center justify-center mb-6">
                  <i className="fab fa-github text-white text-2xl"></i>
                </div>
                <h3 className="text-xl font-bold text-text-primary mb-4">开源项目</h3>
                <p className="text-text-secondary mb-6">贡献于开源社区的技术项目</p>
                <div className="space-y-4">
                  <div className="flex items-center space-x-3 p-3 bg-bg-secondary rounded-lg">
                    <div className="w-8 h-8 bg-primary/10 rounded-lg flex items-center justify-center">
                      <i className="fab fa-github text-primary text-sm"></i>
                    </div>
                    <div className="flex-1">
                      <h4 className="font-semibold text-text-primary text-sm">DeepFakeDetector</h4>
                      <p className="text-xs text-text-secondary">深度伪造检测开源工具</p>
                    </div>
                    <div className="text-xs text-text-secondary">
                      <i className="fas fa-star text-warning"></i>
                      <span className="ml-1">2.3k</span>
                    </div>
                  </div>
                  <div className="flex items-center space-x-3 p-3 bg-bg-secondary rounded-lg">
                    <div className="w-8 h-8 bg-secondary/10 rounded-lg flex items-center justify-center">
                      <i className="fab fa-github text-secondary text-sm"></i>
                    </div>
                    <div className="flex-1">
                      <h4 className="font-semibold text-text-primary text-sm">MediaForensics</h4>
                      <p className="text-xs text-text-secondary">媒体取证工具集</p>
                    </div>
                    <div className="text-xs text-text-secondary">
                      <i className="fas fa-star text-warning"></i>
                      <span className="ml-1">1.8k</span>
                    </div>
                  </div>
                  <div className="flex items-center space-x-3 p-3 bg-bg-secondary rounded-lg">
                    <div className="w-8 h-8 bg-tertiary/10 rounded-lg flex items-center justify-center">
                      <i className="fab fa-github text-tertiary text-sm"></i>
                    </div>
                    <div className="flex-1">
                      <h4 className="font-semibold text-text-primary text-sm">AIGC-Detector</h4>
                      <p className="text-xs text-text-secondary">AI生成内容检测库</p>
                    </div>
                    <div className="text-xs text-text-secondary">
                      <i className="fas fa-star text-warning"></i>
                      <span className="ml-1">1.5k</span>
                    </div>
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

export default TechAdvPage;

