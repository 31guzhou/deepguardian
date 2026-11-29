

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';

interface DetectionHistoryItem {
  id: string;
  type: 'image' | 'audio' | 'video' | 'text';
  typeText: string;
  icon: string;
  iconColor: string;
  time: string;
  result: 'real' | 'fake' | 'suspicious';
  resultText: string;
  resultColor: string;
  resultBg: string;
  reportId: string;
  taskId: string;
}

const UserCenter: React.FC = () => {
  const navigate = useNavigate();
  
  // 状态管理
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isChangePasswordModalOpen, setIsChangePasswordModalOpen] = useState(false);
  const [isDeleteConfirmModalOpen, setIsDeleteConfirmModalOpen] = useState(false);
  const [currentDeleteTaskId, setCurrentDeleteTaskId] = useState<string | null>(null);
  const [historySearchTerm, setHistorySearchTerm] = useState('');
  const [historyFilter, setHistoryFilter] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  
  // 表单状态
  const [changePasswordForm, setChangePasswordForm] = useState({
    currentPassword: '',
    newPassword: '',
    confirmPassword: ''
  });

  // 检测历史数据
  const [detectionHistory] = useState<DetectionHistoryItem[]>([
    {
      id: '1',
      type: 'image',
      typeText: '图片检测',
      icon: 'fas fa-image',
      iconColor: 'text-primary',
      time: '2024-03-20 14:25',
      result: 'real',
      resultText: '真实',
      resultColor: 'text-success',
      resultBg: 'bg-success/10',
      reportId: 'report_001',
      taskId: 'task_001'
    },
    {
      id: '2',
      type: 'video',
      typeText: '视频检测',
      icon: 'fas fa-video',
      iconColor: 'text-secondary',
      time: '2024-03-19 16:42',
      result: 'fake',
      resultText: '伪造',
      resultColor: 'text-danger',
      resultBg: 'bg-danger/10',
      reportId: 'report_002',
      taskId: 'task_002'
    },
    {
      id: '3',
      type: 'text',
      typeText: '文本检测',
      icon: 'fas fa-file-alt',
      iconColor: 'text-tertiary',
      time: '2024-03-18 09:15',
      result: 'suspicious',
      resultText: '可疑',
      resultColor: 'text-warning',
      resultBg: 'bg-warning/10',
      reportId: 'report_003',
      taskId: 'task_003'
    },
    {
      id: '4',
      type: 'audio',
      typeText: '音频检测',
      icon: 'fas fa-microphone',
      iconColor: 'text-success',
      time: '2024-03-17 11:30',
      result: 'real',
      resultText: '真实',
      resultColor: 'text-success',
      resultBg: 'bg-success/10',
      reportId: 'report_004',
      taskId: 'task_004'
    },
    {
      id: '5',
      type: 'image',
      typeText: '图片检测',
      icon: 'fas fa-image',
      iconColor: 'text-primary',
      time: '2024-03-16 15:20',
      result: 'fake',
      resultText: '伪造',
      resultColor: 'text-danger',
      resultBg: 'bg-danger/10',
      reportId: 'report_005',
      taskId: 'task_005'
    }
  ]);

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = '个人中心 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // 移动端菜单切换
  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  // 修改密码表单处理
  const handleChangePasswordInputChange = (field: string, value: string) => {
    setChangePasswordForm(prev => ({
      ...prev,
      [field]: value
    }));
  };

  const handleChangePasswordSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    if (changePasswordForm.newPassword !== changePasswordForm.confirmPassword) {
      alert('新密码和确认密码不一致');
      return;
    }

    if (changePasswordForm.newPassword.length < 6) {
      alert('密码长度不能少于6位');
      return;
    }

    // 模拟修改密码成功
    alert('密码修改成功');
    setIsChangePasswordModalOpen(false);
    setChangePasswordForm({
      currentPassword: '',
      newPassword: '',
      confirmPassword: ''
    });
  };

  // 查看报告
  const handleViewReport = (reportId: string) => {
    navigate(`/report-detail?report_id=${reportId}`);
  };

  // 删除历史记录
  const handleDeleteHistory = (taskId: string) => {
    setCurrentDeleteTaskId(taskId);
    setIsDeleteConfirmModalOpen(true);
  };

  const handleConfirmDelete = () => {
    if (currentDeleteTaskId) {
      // 模拟删除操作
      alert('删除成功');
    }
    setIsDeleteConfirmModalOpen(false);
    setCurrentDeleteTaskId(null);
  };

  // 表格排序
  const handleTableSort = (sortField: string) => {
    console.log(`排序字段: ${sortField}`);
    // 这里可以实现实际的排序逻辑
  };

  // 其他按钮处理
  const handleBindPhone = () => {
    alert('跳转到绑定手机号页面');
  };

  const handleBindEmail = () => {
    alert('跳转到绑定邮箱页面');
  };

  const handleEditProfile = () => {
    alert('跳转到编辑个人信息页面');
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setHistorySearchTerm(e.target.value);
    console.log(`搜索: ${e.target.value}`);
  };

  const handleFilterChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setHistoryFilter(e.target.value);
    console.log(`筛选: ${e.target.value}`);
  };

  const handlePaginationClick = (page: number) => {
    setCurrentPage(page);
    console.log(`跳转到分页: ${page}`);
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
              <Link to="/user-center" className="text-primary font-medium border-b-2 border-primary py-1">个人中心</Link>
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
              <h1 className="text-2xl font-bold text-text-primary">个人中心</h1>
              <nav className="flex items-center space-x-2 text-sm text-text-secondary mt-1">
                <Link to="/home" className="hover:text-primary">首页</Link>
                <i className="fas fa-chevron-right text-xs"></i>
                <span>个人中心</span>
              </nav>
            </div>
          </div>
        </div>

        {/* 个人信息区 */}
        <section className="p-6">
          <div className="bg-white rounded-2xl shadow-card p-8 animate-fade-in">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-text-primary">个人信息</h2>
              <button onClick={handleEditProfile} className="text-primary hover:text-primary/80 font-medium">
                <i className="fas fa-edit mr-2"></i>编辑信息
              </button>
            </div>
            
            <div className="grid md:grid-cols-3 gap-6">
              <div className="space-y-4">
                <div className="flex items-center space-x-4">
                  <div className="w-16 h-16 bg-gradient-to-br from-primary to-secondary rounded-full flex items-center justify-center">
                    <i className="fas fa-user text-white text-2xl"></i>
                  </div>
                  <div>
                    <h3 className="text-lg font-semibold text-text-primary">张三</h3>
                    <p className="text-sm text-text-secondary">普通用户</p>
                  </div>
                </div>
              </div>
              
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-text-secondary">邮箱</span>
                  <span className="text-text-primary">zhangsan@example.com</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-text-secondary">手机号</span>
                  <span className="text-text-primary">138****8888</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-text-secondary">注册时间</span>
                  <span className="text-text-primary">2024-01-15</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-text-secondary">最后登录</span>
                  <span className="text-text-primary">2024-03-20 14:30</span>
                </div>
              </div>
              
              <div className="space-y-3">
                <button 
                  onClick={() => setIsChangePasswordModalOpen(true)}
                  className={`w-full ${styles.btnPrimary} text-white py-3 rounded-lg font-medium`}
                >
                  <i className="fas fa-key mr-2"></i>修改密码
                </button>
                <button onClick={handleBindPhone} className="w-full bg-white border border-border-light text-text-primary py-3 rounded-lg font-medium hover:bg-gray-50 transition-colors">
                  <i className="fas fa-mobile-alt mr-2"></i>绑定手机号
                </button>
                <button onClick={handleBindEmail} className="w-full bg-white border border-border-light text-text-primary py-3 rounded-lg font-medium hover:bg-gray-50 transition-colors">
                  <i className="fas fa-envelope mr-2"></i>绑定邮箱
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* 检测历史区 */}
        <section className="px-6 pb-6">
          <div className="bg-white rounded-2xl shadow-card p-8 animate-slide-up">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-text-primary">检测历史</h2>
              <div className="flex items-center space-x-4">
                <div className="relative">
                  <input 
                    type="text" 
                    value={historySearchTerm}
                    onChange={handleSearchChange}
                    placeholder="搜索检测记录..." 
                    className="pl-10 pr-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                  />
                  <i className="fas fa-search absolute left-3 top-1/2 transform -translate-y-1/2 text-text-secondary"></i>
                </div>
                <select 
                  value={historyFilter}
                  onChange={handleFilterChange}
                  className="px-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                >
                  <option value="">全部类型</option>
                  <option value="image">图片检测</option>
                  <option value="audio">音频检测</option>
                  <option value="video">视频检测</option>
                  <option value="text">文本检测</option>
                </select>
              </div>
            </div>
            
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-border-light">
                    <th 
                      className={`text-left py-3 px-4 font-semibold text-text-secondary ${styles.sortableHeader}`}
                      onClick={() => handleTableSort('type')}
                    >
                      内容类型
                      <i className="fas fa-sort ml-1 text-xs"></i>
                    </th>
                    <th 
                      className={`text-left py-3 px-4 font-semibold text-text-secondary ${styles.sortableHeader}`}
                      onClick={() => handleTableSort('time')}
                    >
                      提交时间
                      <i className="fas fa-sort ml-1 text-xs"></i>
                    </th>
                    <th 
                      className={`text-left py-3 px-4 font-semibold text-text-secondary ${styles.sortableHeader}`}
                      onClick={() => handleTableSort('result')}
                    >
                      检测结果
                      <i className="fas fa-sort ml-1 text-xs"></i>
                    </th>
                    <th className="text-left py-3 px-4 font-semibold text-text-secondary">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {detectionHistory.map((item) => (
                    <tr key={item.id} className={`${styles.tableRow} ${item.id !== detectionHistory[detectionHistory.length - 1].id ? 'border-b border-border-light/50' : ''}`}>
                      <td className="py-3 px-4">
                        <div className="flex items-center space-x-2">
                          <i className={`${item.icon} ${item.iconColor}`}></i>
                          <span>{item.typeText}</span>
                        </div>
                      </td>
                      <td className="py-3 px-4 text-text-primary">{item.time}</td>
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${item.resultBg} ${item.resultColor}`}>
                          <i className={`fas ${item.result === 'real' ? 'fa-check-circle' : item.result === 'fake' ? 'fa-exclamation-triangle' : 'fa-question-circle'} mr-1`}></i>
                          {item.resultText}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center space-x-2">
                          <button 
                            onClick={() => handleViewReport(item.reportId)}
                            className="text-primary hover:text-primary/80 text-sm"
                          >
                            <i className="fas fa-eye mr-1"></i>查看报告
                          </button>
                          <button 
                            onClick={() => handleDeleteHistory(item.taskId)}
                            className="text-danger hover:text-danger/80 text-sm"
                          >
                            <i className="fas fa-trash mr-1"></i>删除
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            
            {/* 分页 */}
            <div className="flex items-center justify-between mt-6">
              <div className="text-sm text-text-secondary">
                显示 1-5 条，共 12 条记录
              </div>
              <div className="flex items-center space-x-2">
                <button 
                  onClick={() => handlePaginationClick(currentPage - 1)}
                  disabled={currentPage === 1}
                  className="px-3 py-1 border border-border-light rounded text-sm text-text-secondary hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <i className="fas fa-chevron-left mr-1"></i>上一页
                </button>
                <button 
                  onClick={() => handlePaginationClick(1)}
                  className={`px-3 py-1 rounded text-sm ${currentPage === 1 ? 'bg-primary text-white' : 'border border-border-light text-text-secondary hover:bg-gray-50'}`}
                >
                  1
                </button>
                <button 
                  onClick={() => handlePaginationClick(2)}
                  className={`px-3 py-1 rounded text-sm ${currentPage === 2 ? 'bg-primary text-white' : 'border border-border-light text-text-secondary hover:bg-gray-50'}`}
                >
                  2
                </button>
                <button 
                  onClick={() => handlePaginationClick(3)}
                  className={`px-3 py-1 rounded text-sm ${currentPage === 3 ? 'bg-primary text-white' : 'border border-border-light text-text-secondary hover:bg-gray-50'}`}
                >
                  3
                </button>
                <button 
                  onClick={() => handlePaginationClick(currentPage + 1)}
                  className="px-3 py-1 border border-border-light rounded text-sm text-text-secondary hover:bg-gray-50"
                >
                  下一页<i className="fas fa-chevron-right ml-1"></i>
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* API使用情况（企业用户可见） */}
        <section className="px-6 pb-6 hidden">
          <div className="bg-white rounded-2xl shadow-card p-8 animate-slide-up">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-text-primary">API使用概况</h2>
              <Link to="/api-manage" className="text-primary hover:text-primary/80 font-medium">
                进入管理后台
                <i className="fas fa-arrow-right ml-1"></i>
              </Link>
            </div>
            
            <div className="grid md:grid-cols-4 gap-6 mb-6">
              <div className="text-center p-4 bg-bg-secondary rounded-xl">
                <div className="text-2xl font-bold text-primary mb-1">1,247</div>
                <div className="text-sm text-text-secondary">本月调用量</div>
              </div>
              <div className="text-center p-4 bg-bg-secondary rounded-xl">
                <div className="text-2xl font-bold text-success mb-1">8,753</div>
                <div className="text-sm text-text-secondary">剩余额度</div>
              </div>
              <div className="text-center p-4 bg-bg-secondary rounded-xl">
                <div className="text-2xl font-bold text-tertiary mb-1">99.8%</div>
                <div className="text-sm text-text-secondary">成功率</div>
              </div>
              <div className="text-center p-4 bg-bg-secondary rounded-xl">
                <div className="text-2xl font-bold text-warning mb-1">0.8s</div>
                <div className="text-sm text-text-secondary">平均响应时间</div>
              </div>
            </div>
            
            <div className="bg-bg-secondary rounded-xl p-4">
              <h3 className="font-semibold text-text-primary mb-3">API密钥状态</h3>
              <div className="grid md:grid-cols-3 gap-4">
                <div className="flex items-center justify-between">
                  <span className="text-text-secondary">活跃密钥</span>
                  <span className="font-semibold text-success">2</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-text-secondary">已禁用</span>
                  <span className="font-semibold text-text-secondary">1</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-text-secondary">总密钥数</span>
                  <span className="font-semibold text-text-primary">3</span>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* 修改密码模态框 */}
      {isChangePasswordModalOpen && (
        <div className="fixed inset-0 z-50">
          <div className={`${styles.modalBackdrop} absolute inset-0`} onClick={() => setIsChangePasswordModalOpen(false)}></div>
          <div className="relative flex items-center justify-center min-h-screen p-4">
            <div className="bg-white rounded-2xl shadow-xl max-w-md w-full p-6">
              <div className="flex items-center justify-between mb-6">
                <h3 className="text-lg font-bold text-text-primary">修改密码</h3>
                <button onClick={() => setIsChangePasswordModalOpen(false)} className="text-text-secondary hover:text-text-primary">
                  <i className="fas fa-times"></i>
                </button>
              </div>
              
              <form onSubmit={handleChangePasswordSubmit} className="space-y-4">
                <div>
                  <label htmlFor="current-password" className="block text-sm font-medium text-text-secondary mb-2">当前密码</label>
                  <input 
                    type="password" 
                    id="current-password" 
                    value={changePasswordForm.currentPassword}
                    onChange={(e) => handleChangePasswordInputChange('currentPassword', e.target.value)}
                    className="w-full px-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary" 
                    required 
                  />
                </div>
                <div>
                  <label htmlFor="new-password" className="block text-sm font-medium text-text-secondary mb-2">新密码</label>
                  <input 
                    type="password" 
                    id="new-password" 
                    value={changePasswordForm.newPassword}
                    onChange={(e) => handleChangePasswordInputChange('newPassword', e.target.value)}
                    className="w-full px-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary" 
                    required 
                  />
                </div>
                <div>
                  <label htmlFor="confirm-password" className="block text-sm font-medium text-text-secondary mb-2">确认新密码</label>
                  <input 
                    type="password" 
                    id="confirm-password" 
                    value={changePasswordForm.confirmPassword}
                    onChange={(e) => handleChangePasswordInputChange('confirmPassword', e.target.value)}
                    className="w-full px-4 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary" 
                    required 
                  />
                </div>
                
                <div className="flex space-x-3 pt-4">
                  <button 
                    type="button" 
                    onClick={() => setIsChangePasswordModalOpen(false)}
                    className="flex-1 px-4 py-2 border border-border-light rounded-lg text-text-secondary hover:bg-gray-50 transition-colors"
                  >
                    取消
                  </button>
                  <button 
                    type="submit" 
                    className={`flex-1 ${styles.btnPrimary} text-white py-2 rounded-lg font-medium`}
                  >
                    确认修改
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* 删除确认模态框 */}
      {isDeleteConfirmModalOpen && (
        <div className="fixed inset-0 z-50">
          <div className={`${styles.modalBackdrop} absolute inset-0`} onClick={() => {
            setIsDeleteConfirmModalOpen(false);
            setCurrentDeleteTaskId(null);
          }}></div>
          <div className="relative flex items-center justify-center min-h-screen p-4">
            <div className="bg-white rounded-2xl shadow-xl max-w-sm w-full p-6">
              <div className="text-center">
                <div className="w-16 h-16 bg-danger/10 rounded-full flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-exclamation-triangle text-danger text-2xl"></i>
                </div>
                <h3 className="text-lg font-bold text-text-primary mb-2">确认删除</h3>
                <p className="text-text-secondary mb-6">确定要删除这条检测记录吗？删除后将无法恢复。</p>
                
                <div className="flex space-x-3">
                  <button 
                    onClick={() => {
                      setIsDeleteConfirmModalOpen(false);
                      setCurrentDeleteTaskId(null);
                    }}
                    className="flex-1 px-4 py-2 border border-border-light rounded-lg text-text-secondary hover:bg-gray-50 transition-colors"
                  >
                    取消
                  </button>
                  <button 
                    onClick={handleConfirmDelete}
                    className="flex-1 bg-danger text-white py-2 rounded-lg font-medium hover:bg-danger/90 transition-colors"
                  >
                    确认删除
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default UserCenter;

