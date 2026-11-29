

import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import styles from './styles.module.css';
import { ObjectionData, FormData } from './types';

const ObjectionHandlePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  
  // 表单状态
  const [formData, setFormData] = useState<FormData>({
    reportId: '',
    contactMethod: '',
    contactInfo: '',
    objectionReason: ''
  });
  
  // UI状态
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showSuccessModal, setShowSuccessModal] = useState(false);
  const [showObjectionDrawer, setShowObjectionDrawer] = useState(false);
  const [selectedObjection, setSelectedObjection] = useState<ObjectionData | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  
  // 模拟数据
  const mockObjections: ObjectionData[] = [
    {
      id: 'OBJ-2024001',
      reportId: 'REP-20240315001',
      submitTime: '2024-03-15 14:30:25',
      status: 'pending',
      statusText: '待处理',
      result: '待处理',
      reason: '检测结果与实际情况不符，图片是真实拍摄的，请求重新检测。',
      contactMethod: '邮箱',
      contactInfo: 'user@example.com',
      reply: null
    },
    {
      id: 'OBJ-2024002',
      reportId: 'REP-20240312008',
      submitTime: '2024-03-12 09:15:42',
      status: 'processing',
      statusText: '处理中',
      result: '专家复核中',
      reason: '音频检测结果显示为AI合成，但这是本人真实录制的语音，希望得到专业解释。',
      contactMethod: '电话',
      contactInfo: '138****5678',
      reply: '我们已收到您的异议申请，正在安排专家进行复核，预计2个工作日内给出结果。'
    },
    {
      id: 'OBJ-2024003',
      reportId: 'REP-20240310015',
      submitTime: '2024-03-10 16:45:18',
      status: 'completed',
      statusText: '已完成',
      result: '维持原结果',
      reason: '视频检测结果显示有篡改嫌疑，但这是原始录制文件，没有经过任何修改。',
      contactMethod: '邮箱和电话',
      contactInfo: 'user2@example.com / 139****9012',
      reply: '经专家复核，确认原检测结果准确。视频中存在明显的帧间不一致性，符合AI换脸特征。如有进一步疑问，请联系客服。'
    },
    {
      id: 'OBJ-2024004',
      reportId: 'REP-20240308022',
      submitTime: '2024-03-08 11:20:33',
      status: 'completed',
      statusText: '已完成',
      result: '修正结果',
      reason: '文本检测误判为AI生成，这是我原创的文章，有创作过程记录。',
      contactMethod: '邮箱',
      contactInfo: 'writer@example.com',
      reply: '感谢您的反馈。经重新检测和人工复核，确认该文本为原创内容，已修正检测结果。给您带来的不便深表歉意。'
    }
  ];

  const pageSize = 10;

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '异议处理 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 从URL参数填充表单
  useEffect(() => {
    const reportIdParam = searchParams.get('report_id');
    if (reportIdParam) {
      setFormData(prev => ({ ...prev, reportId: reportIdParam }));
    }
  }, [searchParams]);

  // 过滤异议列表
  const filteredObjections = searchTerm 
    ? mockObjections.filter(obj => 
        obj.id.toLowerCase().includes(searchTerm.toLowerCase()) ||
        obj.reportId.toLowerCase().includes(searchTerm.toLowerCase()) ||
        obj.statusText.toLowerCase().includes(searchTerm.toLowerCase()) ||
        obj.result.toLowerCase().includes(searchTerm.toLowerCase())
      )
    : mockObjections;

  // 分页逻辑
  const totalPages = Math.ceil(filteredObjections.length / pageSize);
  const startIndex = (currentPage - 1) * pageSize;
  const endIndex = startIndex + pageSize;
  const currentPageData = filteredObjections.slice(startIndex, endIndex);
  const startItem = (currentPage - 1) * pageSize + 1;
  const endItem = Math.min(currentPage * pageSize, filteredObjections.length);

  // 表单处理
  const handleInputChange = (field: keyof FormData, value: string) => {
    setFormData(prev => ({ ...prev, [field]: value }));
  };

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    // 表单验证
    if (!formData.reportId || !formData.contactMethod || !formData.contactInfo || !formData.objectionReason) {
      alert('请填写完整的异议信息');
      return;
    }

    setIsSubmitting(true);

    // 模拟提交
    setTimeout(() => {
      setFormData({
        reportId: '',
        contactMethod: '',
        contactInfo: '',
        objectionReason: ''
      });
      setShowSuccessModal(true);
      setIsSubmitting(false);
    }, 1500);
  };

  const handleFormReset = () => {
    setFormData({
      reportId: '',
      contactMethod: '',
      contactInfo: '',
      objectionReason: ''
    });
  };

  // 搜索处理
  const handleSearch = () => {
    setCurrentPage(1);
  };

  const handleSearchKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSearch();
    }
  };

  // 分页处理
  const handlePageChange = (page: number) => {
    setCurrentPage(page);
  };

  // 抽屉处理
  const handleViewDetail = (objectionId: string) => {
    const objection = mockObjections.find(obj => obj.id === objectionId);
    if (objection) {
      setSelectedObjection(objection);
      setShowObjectionDrawer(true);
    }
  };

  const handleCloseDrawer = () => {
    setShowObjectionDrawer(false);
    setTimeout(() => {
      setSelectedObjection(null);
    }, 300);
  };

  // 模态框处理
  const handleCloseSuccessModal = () => {
    setShowSuccessModal(false);
  };

  // 移动端菜单处理
  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  // 获取状态样式类名
  const getStatusClassName = (status: string) => {
    switch (status) {
      case 'pending':
        return styles.statusPending;
      case 'processing':
        return styles.statusProcessing;
      case 'completed':
        return styles.statusCompleted;
      default:
        return '';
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
              <Link to="/user-center" className={`text-text-secondary hover:text-primary ${styles.navLink}`}>个人中心</Link>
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
            <Link to="/user-center" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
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
        <div className="bg-white border-b border-border-light px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-text-primary">异议处理</h1>
              <nav className="flex items-center space-x-2 text-sm text-text-secondary mt-1">
                <Link to="/home" className={`hover:text-primary ${styles.navLink}`}>首页</Link>
                <i className="fas fa-chevron-right text-xs"></i>
                <Link to="/user-center" className={`hover:text-primary ${styles.navLink}`}>个人中心</Link>
                <i className="fas fa-chevron-right text-xs"></i>
                <span className="text-text-primary">异议处理</span>
              </nav>
            </div>
          </div>
        </div>

        <div className="p-6">
          {/* 提交异议表单 */}
          <section className="mb-8">
            <div className="bg-white rounded-2xl shadow-card p-8 animate-fade-in">
              <h2 className="text-xl font-bold text-text-primary mb-6 flex items-center">
                <i className="fas fa-plus-circle text-primary mr-3"></i>
                提交异议申请
              </h2>
              
              <form onSubmit={handleFormSubmit} className="space-y-6">
                <div className="grid md:grid-cols-2 gap-6">
                  <div className="space-y-2">
                    <label htmlFor="report-id" className="block text-sm font-medium text-text-primary">
                      报告ID <span className="text-danger">*</span>
                    </label>
                    <input 
                      type="text" 
                      id="report-id" 
                      value={formData.reportId}
                      onChange={(e) => handleInputChange('reportId', e.target.value)}
                      className={`w-full px-4 py-3 border border-border-light rounded-lg ${styles.formInputFocus}`}
                      placeholder="请输入要异议的报告ID"
                      required
                    />
                  </div>
                  
                  <div className="space-y-2">
                    <label htmlFor="contact-method" className="block text-sm font-medium text-text-primary">
                      联系方式 <span className="text-danger">*</span>
                    </label>
                    <select 
                      id="contact-method" 
                      value={formData.contactMethod}
                      onChange={(e) => handleInputChange('contactMethod', e.target.value)}
                      className={`w-full px-4 py-3 border border-border-light rounded-lg ${styles.formInputFocus}`}
                      required
                    >
                      <option value="">请选择联系方式</option>
                      <option value="email">邮箱</option>
                      <option value="phone">电话</option>
                      <option value="both">邮箱和电话</option>
                    </select>
                  </div>
                </div>
                
                <div className="space-y-2">
                  <label htmlFor="contact-info" className="block text-sm font-medium text-text-primary">
                    联系信息 <span className="text-danger">*</span>
                  </label>
                  <input 
                    type="text" 
                    id="contact-info" 
                    value={formData.contactInfo}
                    onChange={(e) => handleInputChange('contactInfo', e.target.value)}
                    className={`w-full px-4 py-3 border border-border-light rounded-lg ${styles.formInputFocus}`}
                    placeholder="请输入邮箱地址或手机号码"
                    required
                  />
                </div>
                
                <div className="space-y-2">
                  <label htmlFor="objection-reason" className="block text-sm font-medium text-text-primary">
                    异议理由 <span className="text-danger">*</span>
                  </label>
                  <textarea 
                    id="objection-reason" 
                    rows={5}
                    value={formData.objectionReason}
                    onChange={(e) => handleInputChange('objectionReason', e.target.value)}
                    className={`w-full px-4 py-3 border border-border-light rounded-lg ${styles.formInputFocus} resize-none`}
                    placeholder="请详细描述您对检测结果的异议理由，包括具体的疑点、依据等..."
                    required
                  />
                </div>
                
                <div className="flex justify-end space-x-4 pt-4">
                  <button 
                    type="button" 
                    onClick={handleFormReset}
                    className={`${styles.btnOutline} px-6 py-3 rounded-lg font-medium`}
                  >
                    重置
                  </button>
                  <button 
                    type="submit" 
                    disabled={isSubmitting}
                    className={`${styles.btnPrimary} text-white px-8 py-3 rounded-lg font-medium`}
                  >
                    {isSubmitting ? (
                      <>
                        <i className="fas fa-spinner fa-spin mr-2"></i>
                        提交中...
                      </>
                    ) : (
                      <>
                        <i className="fas fa-paper-plane mr-2"></i>
                        提交异议
                      </>
                    )}
                  </button>
                </div>
              </form>
            </div>
          </section>

          {/* 异议列表 */}
          <section>
            <div className="bg-white rounded-2xl shadow-card p-8 animate-fade-in" style={{animationDelay: '0.2s'}}>
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xl font-bold text-text-primary flex items-center">
                  <i className="fas fa-list-alt text-primary mr-3"></i>
                  我的异议记录
                </h2>
                <div className="flex items-center space-x-2">
                  <input 
                    type="text" 
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    onKeyPress={handleSearchKeyPress}
                    placeholder="搜索异议记录..." 
                    className={`px-4 py-2 border border-border-light rounded-lg ${styles.formInputFocus} w-64`}
                  />
                  <button 
                    onClick={handleSearch}
                    className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100"
                  >
                    <i className="fas fa-search"></i>
                  </button>
                </div>
              </div>
              
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-border-light">
                      <th className="text-left py-3 px-4 font-semibold text-text-primary">异议ID</th>
                      <th className="text-left py-3 px-4 font-semibold text-text-primary">关联报告</th>
                      <th className="text-left py-3 px-4 font-semibold text-text-primary">提交时间</th>
                      <th className="text-left py-3 px-4 font-semibold text-text-primary">状态</th>
                      <th className="text-left py-3 px-4 font-semibold text-text-primary">处理结果</th>
                      <th className="text-left py-3 px-4 font-semibold text-text-primary">操作</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-light">
                    {currentPageData.map((objection) => (
                      <tr key={objection.id} className={`${styles.tableRow} transition-colors`}>
                        <td className="py-3 px-4">
                          <span className="font-medium text-text-primary">{objection.id}</span>
                        </td>
                        <td className="py-3 px-4">
                          <Link to={`/report-detail?report_id=${objection.reportId}`} className="text-primary hover:underline">
                            {objection.reportId}
                          </Link>
                        </td>
                        <td className="py-3 px-4 text-text-secondary">{objection.submitTime}</td>
                        <td className="py-3 px-4">
                          <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusClassName(objection.status)}`}>
                            {objection.statusText}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-text-secondary">{objection.result}</td>
                        <td className="py-3 px-4">
                          <button 
                            onClick={() => handleViewDetail(objection.id)}
                            className="text-primary hover:text-primary/80 text-sm font-medium"
                          >
                            查看详情
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              
              {/* 分页 */}
              <div className="flex items-center justify-between mt-6">
                <div className="text-sm text-text-secondary">
                  显示 <span>{startItem}</span> - <span>{endItem}</span> 条，共 <span>{filteredObjections.length}</span> 条记录
                </div>
                <div className="flex items-center space-x-2">
                  <button 
                    onClick={() => handlePageChange(currentPage - 1)}
                    disabled={currentPage === 1}
                    className="px-3 py-1 border border-border-light rounded-lg hover:bg-gray-50 disabled:opacity-50"
                  >
                    <i className="fas fa-chevron-left"></i>
                  </button>
                  <div className="flex space-x-1">
                    {Array.from({ length: totalPages }, (_, index) => (
                      <button
                        key={index + 1}
                        onClick={() => handlePageChange(index + 1)}
                        className={
                          currentPage === index + 1
                            ? 'px-3 py-1 bg-primary text-white rounded-lg'
                            : 'px-3 py-1 border border-border-light rounded-lg hover:bg-gray-50'
                        }
                      >
                        {index + 1}
                      </button>
                    ))}
                  </div>
                  <button 
                    onClick={() => handlePageChange(currentPage + 1)}
                    disabled={currentPage === totalPages}
                    className="px-3 py-1 border border-border-light rounded-lg hover:bg-gray-50 disabled:opacity-50"
                  >
                    <i className="fas fa-chevron-right"></i>
                  </button>
                </div>
              </div>
            </div>
          </section>
        </div>
      </main>

      {/* 右侧抽屉 - 异议详情 */}
      {showObjectionDrawer && (
        <div className="fixed inset-0 z-50">
          <div className={styles.drawerOverlay} onClick={handleCloseDrawer}></div>
          <div className={`${styles.drawer} ${showObjectionDrawer ? styles.open : ''} absolute right-0 top-0 h-full w-full max-w-2xl bg-white shadow-2xl`}>
            <div className="h-full flex flex-col">
              {/* 抽屉头部 */}
              <div className="flex items-center justify-between p-6 border-b border-border-light">
                <h3 className="text-lg font-semibold text-text-primary">异议详情</h3>
                <button 
                  onClick={handleCloseDrawer}
                  className="p-2 text-text-secondary hover:text-primary rounded-lg hover:bg-gray-100"
                >
                  <i className="fas fa-times"></i>
                </button>
              </div>
              
              {/* 抽屉内容 */}
              <div className="flex-1 overflow-y-auto p-6">
                {selectedObjection && (
                  <div className="space-y-6">
                    <div className="border-b border-border-light pb-4">
                      <h4 className="font-semibold text-text-primary mb-2">基本信息</h4>
                      <div className="grid grid-cols-2 gap-4 text-sm">
                        <div>
                          <span className="text-text-secondary">异议ID：</span>
                          <span className="text-text-primary font-medium">{selectedObjection.id}</span>
                        </div>
                        <div>
                          <span className="text-text-secondary">关联报告：</span>
                          <Link to={`/report-detail?report_id=${selectedObjection.reportId}`} className="text-primary hover:underline">
                            {selectedObjection.reportId}
                          </Link>
                        </div>
                        <div>
                          <span className="text-text-secondary">提交时间：</span>
                          <span className="text-text-primary">{selectedObjection.submitTime}</span>
                        </div>
                        <div>
                          <span className="text-text-secondary">状态：</span>
                          <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${getStatusClassName(selectedObjection.status)}`}>
                            {selectedObjection.statusText}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="border-b border-border-light pb-4">
                      <h4 className="font-semibold text-text-primary mb-2">联系方式</h4>
                      <div className="grid grid-cols-2 gap-4 text-sm">
                        <div>
                          <span className="text-text-secondary">联系方式：</span>
                          <span className="text-text-primary">{selectedObjection.contactMethod}</span>
                        </div>
                        <div>
                          <span className="text-text-secondary">联系信息：</span>
                          <span className="text-text-primary">{selectedObjection.contactInfo}</span>
                        </div>
                      </div>
                    </div>

                    <div className="border-b border-border-light pb-4">
                      <h4 className="font-semibold text-text-primary mb-2">异议理由</h4>
                      <div className="bg-bg-secondary rounded-lg p-4">
                        <p className="text-text-primary text-sm leading-relaxed">{selectedObjection.reason}</p>
                      </div>
                    </div>

                    {selectedObjection.reply && (
                      <div>
                        <h4 className="font-semibold text-text-primary mb-2">处理回复</h4>
                        <div className="bg-primary/5 rounded-lg p-4 border-l-4 border-primary">
                          <div className="flex items-start space-x-2">
                            <i className="fas fa-comment-dots text-primary mt-1"></i>
                            <div>
                              <p className="text-text-primary text-sm leading-relaxed">{selectedObjection.reply}</p>
                            </div>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
              
              {/* 抽屉底部 */}
              <div className="p-6 border-t border-border-light">
                <button 
                  onClick={handleCloseDrawer}
                  className={`w-full ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                >
                  关闭
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 成功提示模态框 */}
      {showSuccessModal && (
        <div className="fixed inset-0 z-50">
          <div className={styles.drawerOverlay} onClick={handleCloseSuccessModal}></div>
          <div className="absolute inset-0 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl shadow-card p-8 max-w-md w-full animate-slide-up">
              <div className="text-center">
                <div className="w-16 h-16 bg-success/10 rounded-full flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-check text-success text-2xl"></i>
                </div>
                <h3 className="text-lg font-semibold text-text-primary mb-2">提交成功</h3>
                <p className="text-text-secondary mb-6">
                  您的异议申请已提交，我们将在3-5个工作日内处理并回复您。
                </p>
                <button 
                  onClick={handleCloseSuccessModal}
                  className={`w-full ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                >
                  确定
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ObjectionHandlePage;

