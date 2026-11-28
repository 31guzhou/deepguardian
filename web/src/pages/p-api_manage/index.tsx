

import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';
import { getStats, ApiError, StatsPayload } from '../../services/api';

// 声明Chart.js的全局类型
declare global {
  interface Window {
    Chart: any;
  }
}

const ApiManagePage: React.FC = () => {
  const navigate = useNavigate();
  
  // 状态管理
  const [showGenerateKeyModal, setShowGenerateKeyModal] = useState(false);
  const [showKeyDetailDrawer, setShowKeyDetailDrawer] = useState(false);
  const [showLogDetailDrawer, setShowLogDetailDrawer] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  
  // 表单状态
  const [keyName, setKeyName] = useState('');
  const [keyPermission, setKeyPermission] = useState('standard');
  const [keyQuota, setKeyQuota] = useState('10000');
  const [logStatusFilter, setLogStatusFilter] = useState('');
  const [logApiFilter, setLogApiFilter] = useState('');
  const [dailyThreshold, setDailyThreshold] = useState(1000);
  const [monthlyThreshold, setMonthlyThreshold] = useState(30000);
  const [errorThreshold, setErrorThreshold] = useState(5);
  const [emailNotification, setEmailNotification] = useState(true);
  const [smsNotification, setSmsNotification] = useState(false);
  const [inappNotification, setInappNotification] = useState(true);
  const [notificationEmail, setNotificationEmail] = useState('admin@company.com');
  const [notificationPhone, setNotificationPhone] = useState('+86 138****8888');
  
  // Chart.js实例引用
  const trendChartRef = useRef<any>(null);
  const statusChartRef = useRef<any>(null);
  // 统计全部来自 GET /v1/stats?range=30d；页面不再写死调用量/成功率
  const [stats, setStats] = useState<StatsPayload | null>(null);
  const [statsError, setStatsError] = useState('');
  const [chartReady, setChartReady] = useState(false);

  // 设置页面标题
  useEffect(() => {
    const originalTitle = document.title;
    document.title = 'API管理后台 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  // Chart.js 载入（沿用原有动态脚本方案；无网络时图表保持空并由页面提示）
  useEffect(() => {
    if (typeof window.Chart !== 'undefined') {
      setChartReady(true);
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://unpkg.byted-static.com/chart.js/4.5.0/dist/chart.umd.js';
    script.onload = () => setChartReady(true);
    document.head.appendChild(script);
    return () => {
      if (script.parentNode) {
        script.parentNode.removeChild(script);
      }
    };
  }, []);

  const loadStats = async () => {
    try {
      const data = await getStats(30);
      setStats(data);
      setStatsError('');
    } catch (error) {
      setStats(null);
      setStatsError(
        error instanceof ApiError
          ? `统计加载失败：${error.message}（${error.code}）`
          : '统计加载失败：网络错误，请确认 VITE_API_BASE_URL 与网关状态'
      );
    }
  };

  useEffect(() => {
    let cancelled = false;
    const run = async () => {
      if (!cancelled) await loadStats();
    };
    run();
    return () => { cancelled = true; };
  }, []);

  // 用 stats.series 重建两张图；无数据时为空图表（页面显示“暂无调用”）
  useEffect(() => {
    if (!chartReady) return;

    const series = (stats?.series || []).filter((point) => point.total > 0);

    const trendCanvas = document.querySelector('#call-trend-chart') as HTMLCanvasElement | null;
    if (trendCanvas && !trendChartRef.current) {
      const trendCtx = trendCanvas.getContext('2d');
      if (trendCtx) {
        trendChartRef.current = new window.Chart(trendCtx, {
          type: 'line',
          data: {
            labels: series.map((point) => point.date.slice(5).replace('-', '/')),
            datasets: [{
              label: '调用量',
              data: series.map((point) => point.total),
              borderColor: '#3B82F6',
              backgroundColor: 'rgba(59, 130, 246, 0.1)',
              tension: 0.4,
              fill: true
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              y: { beginAtZero: true, grid: { color: 'rgba(0, 0, 0, 0.1)' } },
              x: { grid: { display: false } }
            }
          }
        });
      }
    }

    const statusCanvas = document.querySelector('#status-stats-chart') as HTMLCanvasElement | null;
    if (statusCanvas && !statusChartRef.current) {
      const statusCtx = statusCanvas.getContext('2d');
      const success = stats?.success || 0;
      const failed = stats?.failed || 0;
      if (statusCtx) {
        statusChartRef.current = new window.Chart(statusCtx, {
          type: 'doughnut',
          data: {
            labels: ['成功', '失败'],
            datasets: [{
              data: success + failed > 0 ? [success, failed] : [],
              backgroundColor: ['#10B981', '#EF4444'],
              borderWidth: 0
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: {
                position: 'bottom',
                labels: { padding: 20, usePointStyle: true }
              }
            }
          }
        });
      }
    }

    return () => {
      if (trendChartRef.current) {
        trendChartRef.current.destroy();
        trendChartRef.current = null;
      }
      if (statusChartRef.current) {
        statusChartRef.current.destroy();
        statusChartRef.current = null;
      }
    };
  }, [chartReady, stats]);

  // 事件处理函数
  const handleGenerateKey = () => {
    if (!keyName.trim()) {
      alert('请输入密钥名称');
      return;
    }
    
    console.log('生成新密钥:', { keyName, keyPermission, keyQuota });
    setShowGenerateKeyModal(false);
    alert('API密钥生成成功！');
    
    // 清空表单
    setKeyName('');
    setKeyPermission('standard');
    setKeyQuota('10000');
  };

  const handleKeyAction = (action: string, keyId: string) => {
    if (action === '禁用' || action === '启用') {
      if (confirm(`确定要${action}此API密钥吗？`)) {
        console.log(`${action}密钥`, keyId);
        alert(`密钥已${action}成功！`);
      }
    } else if (action === '删除') {
      if (confirm('确定要删除此API密钥吗？删除后无法恢复。')) {
        console.log('删除密钥', keyId);
        alert('密钥删除成功！');
      }
    }
  };

  const handleLogFilter = () => {
    console.log('筛选日志:', { logStatusFilter, logApiFilter });
    alert('筛选条件已应用！');
  };

  const handleAlertSettingsSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    console.log('保存预警设置:', { dailyThreshold, monthlyThreshold, errorThreshold });
    console.log('保存通知设置:', { 
      emailNotification, smsNotification, inappNotification, 
      notificationEmail, notificationPhone 
    });
    
    alert('预警设置保存成功！');
  };

  const handleRefresh = () => {
    loadStats();
  };

  const handleLogout = () => {
    if (confirm('确定要退出登录吗？')) {
      console.log('退出登录');
      navigate('/login');
    }
  };

  const handleModalOverlayClick = (e: React.MouseEvent, closeHandler: () => void) => {
    if (e.target === e.currentTarget) {
      closeHandler();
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
              <button onClick={handleLogout} className={`text-text-secondary hover:text-danger ${styles.navLink}`}>退出登录</button>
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
            <Link to="/api-manage" className="flex items-center space-x-3 px-3 py-2 rounded-lg bg-primary/10 text-primary font-medium">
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
              <h1 className="text-2xl font-bold text-text-primary">API管理后台</h1>
              <nav className="flex items-center space-x-2 text-sm text-text-secondary mt-1">
                <Link to="/home" className="hover:text-primary">首页</Link>
                <i className="fas fa-chevron-right text-xs"></i>
                <span>API管理</span>
              </nav>
            </div>
            <div className="flex items-center space-x-3">
              <button onClick={handleRefresh} className="px-4 py-2 text-text-secondary hover:text-primary border border-border-light rounded-lg hover:bg-gray-50 transition-colors">
                <i className="fas fa-sync-alt mr-2"></i>刷新
              </button>
            </div>
          </div>
        </div>

        {/* API密钥管理区 */}
        <section className="p-6">
          <div className="bg-white rounded-2xl shadow-card p-6">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-text-primary">API密钥管理</h2>
              <button 
                onClick={() => setShowGenerateKeyModal(true)}
                className={`${styles.btnPrimary} text-white px-6 py-2 rounded-lg font-medium`}
              >
                <i className="fas fa-plus mr-2"></i>生成新密钥
              </button>
            </div>
            
            {/* API密钥列表 */}
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-border-light">
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">密钥ID</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">创建时间</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">状态</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">权限</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-primary">API_KEY_001</td>
                    <td className="py-3 px-4 text-text-secondary">2024-01-15 14:30:25</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusActive}`}>启用</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">标准权限</td>
                    <td className="py-3 px-4">
                      <div className="flex items-center space-x-2">
                        <button 
                          onClick={() => setShowKeyDetailDrawer(true)}
                          className="text-text-secondary hover:text-primary" 
                          title="查看详情"
                        >
                          <i className="fas fa-eye"></i>
                        </button>
                        <button 
                          onClick={() => handleKeyAction('禁用', 'API_KEY_001')}
                          className="text-text-secondary hover:text-warning" 
                          title="禁用"
                        >
                          <i className="fas fa-ban"></i>
                        </button>
                        <button 
                          onClick={() => handleKeyAction('删除', 'API_KEY_001')}
                          className="text-text-secondary hover:text-danger" 
                          title="删除"
                        >
                          <i className="fas fa-trash"></i>
                        </button>
                      </div>
                    </td>
                  </tr>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-primary">API_KEY_002</td>
                    <td className="py-3 px-4 text-text-secondary">2024-01-10 09:15:30</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusInactive}`}>禁用</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">只读权限</td>
                    <td className="py-3 px-4">
                      <div className="flex items-center space-x-2">
                        <button 
                          onClick={() => setShowKeyDetailDrawer(true)}
                          className="text-text-secondary hover:text-primary" 
                          title="查看详情"
                        >
                          <i className="fas fa-eye"></i>
                        </button>
                        <button 
                          onClick={() => handleKeyAction('启用', 'API_KEY_002')}
                          className="text-text-secondary hover:text-success" 
                          title="启用"
                        >
                          <i className="fas fa-check"></i>
                        </button>
                        <button 
                          onClick={() => handleKeyAction('删除', 'API_KEY_002')}
                          className="text-text-secondary hover:text-danger" 
                          title="删除"
                        >
                          <i className="fas fa-trash"></i>
                        </button>
                      </div>
                    </td>
                  </tr>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-primary">API_KEY_003</td>
                    <td className="py-3 px-4 text-text-secondary">2024-01-05 16:45:12</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusActive}`}>启用</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">管理员权限</td>
                    <td className="py-3 px-4">
                      <div className="flex items-center space-x-2">
                        <button 
                          onClick={() => setShowKeyDetailDrawer(true)}
                          className="text-text-secondary hover:text-primary" 
                          title="查看详情"
                        >
                          <i className="fas fa-eye"></i>
                        </button>
                        <button 
                          onClick={() => handleKeyAction('禁用', 'API_KEY_003')}
                          className="text-text-secondary hover:text-warning" 
                          title="禁用"
                        >
                          <i className="fas fa-ban"></i>
                        </button>
                        <button 
                          onClick={() => handleKeyAction('删除', 'API_KEY_003')}
                          className="text-text-secondary hover:text-danger" 
                          title="删除"
                        >
                          <i className="fas fa-trash"></i>
                        </button>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>

        {/* 调用量统计区 */}
        <section className="px-6 pb-6">
          <div className="bg-white rounded-2xl shadow-card p-6">
            <h2 className="text-xl font-bold text-text-primary mb-6">调用量统计</h2>
            
            <div className="grid md:grid-cols-2 gap-6 mb-6">
              {/* 调用趋势图 */}
              <div className="bg-gray-50 rounded-xl p-4">
                <h3 className="font-semibold text-text-primary mb-4">调用趋势</h3>
                <canvas id="call-trend-chart" width="400" height="200"></canvas>
                {(!stats || stats.total === 0) && (
                  <p className="text-sm text-text-secondary text-center mt-2">暂无调用</p>
                )}
              </div>
              
              {/* 状态统计 */}
              <div className="bg-gray-50 rounded-xl p-4">
                <h3 className="font-semibold text-text-primary mb-4">状态统计</h3>
                <canvas id="status-stats-chart" width="400" height="200"></canvas>
                {(!stats || stats.total === 0) && (
                  <p className="text-sm text-text-secondary text-center mt-2">暂无调用</p>
                )}
              </div>
            </div>
            
            {/* 关键指标：GET /v1/stats 字段，未测/无数据显示 — */}
            {statsError && (
              <div className="mb-4 bg-danger/5 border border-danger/20 rounded-lg p-3 text-sm text-danger">
                {statsError}
              </div>
            )}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="bg-gradient-to-br from-primary/10 to-primary/5 rounded-xl p-4 text-center">
                <div className="text-2xl font-bold text-primary">
                  {stats && stats.series.length > 0 ? stats.series[stats.series.length - 1].total : '—'}
                </div>
                <div className="text-sm text-text-secondary">今日调用</div>
              </div>
              <div className="bg-gradient-to-br from-success/10 to-success/5 rounded-xl p-4 text-center">
                <div className="text-2xl font-bold text-success">
                  {stats && stats.success_rate !== null && stats.success_rate !== undefined
                    ? `${(stats.success_rate * 100).toFixed(1)}%`
                    : '—'}
                </div>
                <div className="text-sm text-text-secondary">成功率</div>
              </div>
              <div className="bg-gradient-to-br from-warning/10 to-warning/5 rounded-xl p-4 text-center">
                <div className="text-2xl font-bold text-warning">
                  {stats && typeof stats.failed === 'number' ? stats.failed : '—'}
                </div>
                <div className="text-sm text-text-secondary">失败次数</div>
              </div>
              <div className="bg-gradient-to-br from-secondary/10 to-secondary/5 rounded-xl p-4 text-center">
                <div className="text-2xl font-bold text-secondary">
                  {stats && stats.avg_latency_ms !== null && stats.avg_latency_ms !== undefined
                    ? `${(stats.avg_latency_ms / 1000).toFixed(2)}s`
                    : '—'}
                </div>
                <div className="text-sm text-text-secondary">平均响应时间</div>
              </div>
            </div>
          </div>
        </section>

        {/* 调用日志查询区 */}
        <section className="px-6 pb-6">
          <div className="bg-white rounded-2xl shadow-card p-6">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-bold text-text-primary">调用日志</h2>
              <div className="flex items-center space-x-3">
                <select 
                  value={logStatusFilter}
                  onChange={(e) => setLogStatusFilter(e.target.value)}
                  className="px-3 py-2 border border-border-light rounded-lg text-sm"
                >
                  <option value="">全部状态</option>
                  <option value="success">成功</option>
                  <option value="failed">失败</option>
                </select>
                <select 
                  value={logApiFilter}
                  onChange={(e) => setLogApiFilter(e.target.value)}
                  className="px-3 py-2 border border-border-light rounded-lg text-sm"
                >
                  <option value="">全部接口</option>
                  <option value="image">图片检测</option>
                  <option value="audio">音频检测</option>
                  <option value="video">视频检测</option>
                  <option value="text">文本检测</option>
                </select>
                <button onClick={handleLogFilter} className="px-4 py-2 bg-primary text-white rounded-lg text-sm">
                  <i className="fas fa-filter mr-2"></i>筛选
                </button>
              </div>
            </div>
            
            {/* 调用日志列表 */}
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-border-light">
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">调用时间</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">API密钥</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">接口</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">状态</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">响应时间(ms)</th>
                    <th className="text-left py-3 px-4 font-semibold text-text-primary">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-secondary">2024-01-15 14:30:25</td>
                    <td className="py-3 px-4 text-text-primary">API_KEY_001</td>
                    <td className="py-3 px-4 text-text-secondary">图片检测</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusSuccess}`}>成功</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">245</td>
                    <td className="py-3 px-4">
                      <button 
                        onClick={() => setShowLogDetailDrawer(true)}
                        className="text-text-secondary hover:text-primary" 
                        title="查看详情"
                      >
                        <i className="fas fa-eye"></i>
                      </button>
                    </td>
                  </tr>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-secondary">2024-01-15 14:28:15</td>
                    <td className="py-3 px-4 text-text-primary">API_KEY_003</td>
                    <td className="py-3 px-4 text-text-secondary">视频检测</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusSuccess}`}>成功</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">1,256</td>
                    <td className="py-3 px-4">
                      <button 
                        onClick={() => setShowLogDetailDrawer(true)}
                        className="text-text-secondary hover:text-primary" 
                        title="查看详情"
                      >
                        <i className="fas fa-eye"></i>
                      </button>
                    </td>
                  </tr>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-secondary">2024-01-15 14:25:42</td>
                    <td className="py-3 px-4 text-text-primary">API_KEY_001</td>
                    <td className="py-3 px-4 text-text-secondary">音频检测</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusFailed}`}>失败</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">500</td>
                    <td className="py-3 px-4">
                      <button 
                        onClick={() => setShowLogDetailDrawer(true)}
                        className="text-text-secondary hover:text-primary" 
                        title="查看详情"
                      >
                        <i className="fas fa-eye"></i>
                      </button>
                    </td>
                  </tr>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-secondary">2024-01-15 14:22:18</td>
                    <td className="py-3 px-4 text-text-primary">API_KEY_002</td>
                    <td className="py-3 px-4 text-text-secondary">文本检测</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusSuccess}`}>成功</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">189</td>
                    <td className="py-3 px-4">
                      <button 
                        onClick={() => setShowLogDetailDrawer(true)}
                        className="text-text-secondary hover:text-primary" 
                        title="查看详情"
                      >
                        <i className="fas fa-eye"></i>
                      </button>
                    </td>
                  </tr>
                  <tr className="border-b border-border-light hover:bg-gray-50 transition-colors">
                    <td className="py-3 px-4 text-text-secondary">2024-01-15 14:20:33</td>
                    <td className="py-3 px-4 text-text-primary">API_KEY_003</td>
                    <td className="py-3 px-4 text-text-secondary">图片检测</td>
                    <td className="py-3 px-4">
                      <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusSuccess}`}>成功</span>
                    </td>
                    <td className="py-3 px-4 text-text-secondary">312</td>
                    <td className="py-3 px-4">
                      <button 
                        onClick={() => setShowLogDetailDrawer(true)}
                        className="text-text-secondary hover:text-primary" 
                        title="查看详情"
                      >
                        <i className="fas fa-eye"></i>
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            
            {/* 分页 */}
            <div className="flex items-center justify-between mt-6">
              <div className="text-sm text-text-secondary">
                显示 1-10 条，共 156 条记录
              </div>
              <div className="flex items-center space-x-2">
                <button className="px-3 py-1 border border-border-light rounded text-sm hover:bg-gray-50">上一页</button>
                <button className="px-3 py-1 bg-primary text-white rounded text-sm">1</button>
                <button className="px-3 py-1 border border-border-light rounded text-sm hover:bg-gray-50">2</button>
                <button className="px-3 py-1 border border-border-light rounded text-sm hover:bg-gray-50">3</button>
                <button className="px-3 py-1 border border-border-light rounded text-sm hover:bg-gray-50">下一页</button>
              </div>
            </div>
          </div>
        </section>

        {/* 使用量预警设置区 */}
        <section className="px-6 pb-6">
          <div className="bg-white rounded-2xl shadow-card p-6">
            <h2 className="text-xl font-bold text-text-primary mb-6">使用量预警设置</h2>
            
            <div className="grid md:grid-cols-2 gap-6">
              {/* 预警阈值设置 */}
              <div className="bg-gray-50 rounded-xl p-6">
                <h3 className="font-semibold text-text-primary mb-4">预警阈值</h3>
                <form onSubmit={handleAlertSettingsSubmit} className="space-y-4">
                  <div>
                    <label htmlFor="daily-threshold" className="block text-sm font-medium text-text-primary mb-2">每日调用量预警阈值</label>
                    <input 
                      type="number" 
                      id="daily-threshold" 
                      value={dailyThreshold}
                      onChange={(e) => setDailyThreshold(Number(e.target.value))}
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary"
                    />
                  </div>
                  <div>
                    <label htmlFor="monthly-threshold" className="block text-sm font-medium text-text-primary mb-2">每月调用量预警阈值</label>
                    <input 
                      type="number" 
                      id="monthly-threshold" 
                      value={monthlyThreshold}
                      onChange={(e) => setMonthlyThreshold(Number(e.target.value))}
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary"
                    />
                  </div>
                  <div>
                    <label htmlFor="error-threshold" className="block text-sm font-medium text-text-primary mb-2">错误率预警阈值(%)</label>
                    <input 
                      type="number" 
                      id="error-threshold" 
                      value={errorThreshold}
                      onChange={(e) => setErrorThreshold(Number(e.target.value))}
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary"
                    />
                  </div>
                  <button type="submit" className={`w-full ${styles.btnPrimary} text-white py-2 rounded-lg font-medium`}>
                    <i className="fas fa-save mr-2"></i>保存设置
                  </button>
                </form>
              </div>
              
              {/* 通知方式设置 */}
              <div className="bg-gray-50 rounded-xl p-6">
                <h3 className="font-semibold text-text-primary mb-4">通知方式</h3>
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <label className="text-sm font-medium text-text-primary">邮件通知</label>
                    <input 
                      type="checkbox" 
                      checked={emailNotification}
                      onChange={(e) => setEmailNotification(e.target.checked)}
                      className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                    />
                  </div>
                  <div className="flex items-center justify-between">
                    <label className="text-sm font-medium text-text-primary">短信通知</label>
                    <input 
                      type="checkbox" 
                      checked={smsNotification}
                      onChange={(e) => setSmsNotification(e.target.checked)}
                      className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                    />
                  </div>
                  <div className="flex items-center justify-between">
                    <label className="text-sm font-medium text-text-primary">站内信通知</label>
                    <input 
                      type="checkbox" 
                      checked={inappNotification}
                      onChange={(e) => setInappNotification(e.target.checked)}
                      className="w-4 h-4 text-primary border-border-light rounded focus:ring-primary"
                    />
                  </div>
                  <div className="pt-4">
                    <h4 className="text-sm font-medium text-text-primary mb-2">接收邮箱</h4>
                    <input 
                      type="email" 
                      value={notificationEmail}
                      onChange={(e) => setNotificationEmail(e.target.value)}
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary text-sm"
                    />
                  </div>
                  <div>
                    <h4 className="text-sm font-medium text-text-primary mb-2">接收手机号</h4>
                    <input 
                      type="tel" 
                      value={notificationPhone}
                      onChange={(e) => setNotificationPhone(e.target.value)}
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary text-sm"
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* 生成新密钥模态框 */}
      {showGenerateKeyModal && (
        <div className="fixed inset-0 z-50">
          <div 
            className={styles.modalOverlay}
            onClick={(e) => handleModalOverlayClick(e, () => setShowGenerateKeyModal(false))}
          ></div>
          <div className="relative flex items-center justify-center min-h-screen p-4">
            <div className="bg-white rounded-2xl shadow-xl max-w-md w-full">
              <div className="p-6">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-bold text-text-primary">生成新API密钥</h3>
                  <button 
                    onClick={() => setShowGenerateKeyModal(false)}
                    className="text-text-secondary hover:text-text-primary"
                  >
                    <i className="fas fa-times"></i>
                  </button>
                </div>
                
                <div className="space-y-4">
                  <div>
                    <label htmlFor="key-name" className="block text-sm font-medium text-text-primary mb-2">密钥名称</label>
                    <input 
                      type="text" 
                      id="key-name" 
                      value={keyName}
                      onChange={(e) => setKeyName(e.target.value)}
                      placeholder="请输入密钥名称" 
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary"
                    />
                  </div>
                  
                  <div>
                    <label htmlFor="key-permission" className="block text-sm font-medium text-text-primary mb-2">权限级别</label>
                    <select 
                      id="key-permission" 
                      value={keyPermission}
                      onChange={(e) => setKeyPermission(e.target.value)}
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary"
                    >
                      <option value="standard">标准权限</option>
                      <option value="read-only">只读权限</option>
                      <option value="admin">管理员权限</option>
                    </select>
                  </div>
                  
                  <div>
                    <label htmlFor="key-quota" className="block text-sm font-medium text-text-primary mb-2">月调用额度</label>
                    <select 
                      id="key-quota" 
                      value={keyQuota}
                      onChange={(e) => setKeyQuota(e.target.value)}
                      className="w-full px-3 py-2 border border-border-light rounded-lg focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary"
                    >
                      <option value="10000">1万次/月</option>
                      <option value="50000">5万次/月</option>
                      <option value="100000">10万次/月</option>
                      <option value="unlimited">无限制</option>
                    </select>
                  </div>
                </div>
              </div>
              
              <div className="bg-gray-50 px-6 py-4 rounded-b-2xl">
                <div className="flex items-center justify-end space-x-3">
                  <button 
                    onClick={() => setShowGenerateKeyModal(false)}
                    className="px-4 py-2 text-text-secondary border border-border-light rounded-lg hover:bg-gray-50 transition-colors"
                  >
                    取消
                  </button>
                  <button 
                    onClick={handleGenerateKey}
                    className={`px-4 py-2 ${styles.btnPrimary} text-white rounded-lg font-medium`}
                  >
                    生成密钥
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 密钥详情抽屉 */}
      {showKeyDetailDrawer && (
        <div className="fixed inset-y-0 right-0 z-50">
          <div 
            className={styles.drawerOverlay}
            onClick={(e) => handleModalOverlayClick(e, () => setShowKeyDetailDrawer(false))}
          ></div>
          <div className="relative flex h-full max-w-md w-full">
            <div className="bg-white shadow-xl flex flex-col w-full">
              <div className="flex items-center justify-between p-6 border-b border-border-light">
                <h3 className="text-lg font-bold text-text-primary">密钥详情</h3>
                <button 
                  onClick={() => setShowKeyDetailDrawer(false)}
                  className="text-text-secondary hover:text-text-primary"
                >
                  <i className="fas fa-times"></i>
                </button>
              </div>
              
              <div className="flex-1 p-6 overflow-y-auto">
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">密钥ID</label>
                    <div className="text-text-primary font-mono text-sm">API_KEY_001</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">密钥值</label>
                    <div className="bg-gray-50 px-3 py-2 rounded-lg font-mono text-sm text-text-primary">
                      sk_live_5f8d9a7b2c4e6f8a1b3c5e7f9a2b4c6d
                    </div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">创建时间</label>
                    <div className="text-text-primary">2024-01-15 14:30:25</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">状态</label>
                    <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusActive}`}>启用</span>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">权限级别</label>
                    <div className="text-text-primary">标准权限</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">月调用额度</label>
                    <div className="text-text-primary">10万次/月</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">本月已使用</label>
                    <div className="text-text-primary">2,456 次 (2.46%)</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">创建人</label>
                    <div className="text-text-primary">管理员</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 日志详情抽屉 */}
      {showLogDetailDrawer && (
        <div className="fixed inset-y-0 right-0 z-50">
          <div 
            className={styles.drawerOverlay}
            onClick={(e) => handleModalOverlayClick(e, () => setShowLogDetailDrawer(false))}
          ></div>
          <div className="relative flex h-full max-w-md w-full">
            <div className="bg-white shadow-xl flex flex-col w-full">
              <div className="flex items-center justify-between p-6 border-b border-border-light">
                <h3 className="text-lg font-bold text-text-primary">调用日志详情</h3>
                <button 
                  onClick={() => setShowLogDetailDrawer(false)}
                  className="text-text-secondary hover:text-text-primary"
                >
                  <i className="fas fa-times"></i>
                </button>
              </div>
              
              <div className="flex-1 p-6 overflow-y-auto">
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">调用时间</label>
                    <div className="text-text-primary">2024-01-15 14:30:25</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">API密钥</label>
                    <div className="text-text-primary">API_KEY_001</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">调用接口</label>
                    <div className="text-text-primary">图片检测API</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">请求参数</label>
                    <div className="bg-gray-50 px-3 py-2 rounded-lg font-mono text-sm text-text-primary overflow-x-auto">
                      {`{
  "image_url": "https://s.coze.cn/image/BNZ28UhmU5c/",
  "detect_type": "all",
  "confidence_threshold": 0.8
}`}
                    </div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">响应结果</label>
                    <div className="bg-gray-50 px-3 py-2 rounded-lg font-mono text-sm text-text-primary overflow-x-auto">
                      {`{
  "status": "success",
  "result": "real",
  "confidence": 0.95,
  "analysis": "未检测到明显伪造痕迹"
}`}
                    </div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">状态</label>
                    <span className={`px-3 py-1 rounded-full text-sm font-medium ${styles.statusSuccess}`}>成功</span>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">响应时间</label>
                    <div className="text-text-primary">245 ms</div>
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-text-secondary mb-1">IP地址</label>
                    <div className="text-text-primary">192.168.1.100</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ApiManagePage;

