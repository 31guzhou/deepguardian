

import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styles from './styles.module.css';
import { API_BASE } from '../../services/api';

interface ApiDetail {
  id: string;
  title: string;
  description: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  url: string;
  /** 未实装能力标注（后端 501 / 规划中） */
  statusBadge?: string;
  requestParams: Array<{
    name: string;
    type: string;
    required: boolean;
    description: string;
  }>;
  responseFields?: Array<{
    name: string;
    type: string;
    description: string;
  }>;
  codeExamples?: Array<{
    language: string;
    code: string;
  }>;
}

const ApiDocPage: React.FC = () => {
  const navigate = useNavigate();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [activeApiId, setActiveApiId] = useState('image-detect');

  useEffect(() => {
    const originalTitle = document.title;
    document.title = 'API文档 - DeepGuardian';
    return () => { document.title = originalTitle; };
  }, []);

  const apiDetails: ApiDetail[] = [
    {
      id: 'image-detect',
      title: '图片检测API',
      description: '检测图片是否为AI生成、PS篡改或合成内容',
      method: 'POST',
      url: `${API_BASE}/v1/detect/image`,
      requestParams: [
        {
          name: 'file',
          type: 'file',
          required: true,
          description: '待检测的图片文件（multipart 字段名 file），支持 JPG/PNG/WEBP，最大 10MB'
        },
        {
          name: 'scene',
          type: 'string',
          required: false,
          description: '场景：free/judicial/financial/ticket，默认 free'
        },
        {
          name: 'api_key',
          type: 'string',
          required: true,
          description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单'
        },
        {
          name: 'detect_types',
          type: 'array',
          required: false,
          description: '检测类型，可选值：ai_generated, photoshop, splicing'
        }
      ],
      responseFields: [
        { name: 'task_id', type: 'string', description: '检测任务ID' },
        { name: 'result', type: 'string', description: '检测结果：real, fake, suspicious' },
        { name: 'confidence', type: 'number', description: '置信度，0-100%' },
        { name: 'analysis', type: 'object', description: '详细分析结果' }
      ],
      codeExamples: [
        {
          language: 'Python',
          code: `import requests

url = "${API_BASE}/v1/detect/image"
api_key = "your_api_key_here"
image_path = "test_image.jpg"

files = {"file": open(image_path, "rb")}
headers = {"X-Api-Key": api_key}

response = requests.post(url, files=files, headers=headers)
result = response.json()

print(result)`
        },
        {
          language: 'JavaScript',
          code: `const axios = require('axios');
const FormData = require('form-data');
const fs = require('fs');

const url = '${API_BASE}/v1/detect/image';
const apiKey = 'your_api_key_here';
const imagePath = 'test_image.jpg';

const form = new FormData();
form.append('file', fs.createReadStream(imagePath));

axios.post(url, form, {
  headers: { ...form.getHeaders(), 'X-Api-Key': apiKey }
})
.then(response => {
  console.log(response.data);
})
.catch(error => {
  console.error(error);
});`
        }
      ]
    },
    {
      id: 'audio-detect',
      title: '音频检测API',
      description: '检测 WAV 中的复制段与拼接突变（基线规则，阈值未校准）',
      method: 'POST',
      url: `${API_BASE}/v1/detect/audio`,
      requestParams: [
        {
          name: 'file',
          type: 'file',
          required: true,
          description: '待检测音频（multipart 字段名 file）；仅 WAV PCM，最大 50MB（无 ffmpeg，MP3 请先转 WAV）'
        },
        {
          name: 'api_key',
          type: 'string',
          required: true,
          description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单'
        }
      ],
      responseFields: [
        { name: 'task_id', type: 'string', description: '检测任务ID' },
        { name: 'result', type: 'string', description: '检测结果：real, fake, suspicious' },
        { name: 'confidence', type: 'number', description: '置信度，0-100%' },
        { name: 'analysis', type: 'object', description: '详细分析结果' }
      ]
    },
    {
      id: 'video-detect',
      title: '视频检测API',
      description: '按 1fps 最多抽 6 帧复用图像通道（基线，抽样参数未标定）',
      method: 'POST',
      url: `${API_BASE}/v1/detect/video`,
      requestParams: [
        {
          name: 'file',
          type: 'file',
          required: true,
          description: '待检测视频（multipart 字段名 file），MP4/AVI/MOV 等，最大 200MB'
        },
        {
          name: 'scene',
          type: 'string',
          required: false,
          description: '场景：free/judicial/financial/ticket'
        },
        {
          name: 'api_key',
          type: 'string',
          required: true,
          description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单'
        }
      ]
    },
    {
      id: 'text-detect',
      title: '文本检测API',
      description: '检测复制粘贴型重复段落（字符 n-gram；基线，阈值未校准）',
      method: 'POST',
      url: `${API_BASE}/v1/detect/text`,
      requestParams: [
        {
          name: 'text',
          type: 'string',
          required: true,
          description: '待检测的文本内容（JSON body），最大 10000 字符'
        },
        {
          name: 'scene',
          type: 'string',
          required: false,
          description: '场景：free/judicial/financial/ticket'
        },
        {
          name: 'api_key',
          type: 'string',
          required: true,
          description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送'
        }
      ]
    },
    {
      id: 'deepfake-detect',
      title: '深度伪造检测API',
      description: '肤色人脸候选 + 高通残差/块效应/色度高频取证（基线启发式，不是 deepfake 模型）',
      method: 'POST',
      url: `${API_BASE}/v1/detect/deepfake`,
      requestParams: [
        {
          name: 'file',
          type: 'file',
          required: true,
          description: '含人脸的图片（multipart 字段名 file），最大 10MB；未检出人脸时返回 undetermined'
        },
        {
          name: 'api_key',
          type: 'string',
          required: true,
          description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送'
        }
      ],
      responseFields: [
        { name: 'task_id', type: 'string', description: '检测任务ID（已落库）' },
        { name: 'verdict', type: 'string', description: 'real / fake / suspicious / undetermined' },
        { name: 'report_id', type: 'string', description: '报告ID（GET /v1/report/{id}）' },
        { name: 'evidence.boxes', type: 'array', description: '人脸候选框（归一化 0-1）' }
      ]
    },
    {
      id: 'batch-detect',
      title: '批量检测API',
      description: '批量提交多个文件进行检测，提高检测效率',
      method: 'POST',
      url: `${API_BASE}/v1/detect/batch`,
      requestParams: [
        {
          name: 'files',
          type: 'array',
          required: true,
          description: '待检测的文件数组，支持混合类型，单次最多50个文件'
        },
        {
          name: 'api_key',
          type: 'string',
          required: true,
          description: 'API密钥，用于身份验证'
        },
        {
          name: 'callback_url',
          type: 'string',
          required: false,
          description: '检测完成后的回调地址'
        }
      ]
    },
    {
      id: 'report-get',
      title: '报告获取API',
      description: '获取检测报告的详细信息',
      method: 'GET',
      url: `${API_BASE}/v1/report/{report_id}`,
      requestParams: [
        {
          name: 'task_id',
          type: 'string',
          required: true,
          description: '检测任务ID，在URL路径中'
        },
        {
          name: 'api_key',
          type: 'string',
          required: true,
          description: 'API密钥，用于身份验证'
        },
        {
          name: 'format',
          type: 'string',
          required: false,
          description: '报告格式，可选值：json, pdf, html'
        }
      ]
    },
    {
      id: 'custom-algorithm',
      title: '自定义算法API',
      description: '未实装：后端返回 501 not_implemented，首版仅支持平台内置算法，不接收 .py 上传',
      method: 'POST',
      url: `${API_BASE}/v1/algorithm/custom`,
      statusBadge: '501 暂不支持',
      requestParams: [
        {
          name: '（无）',
          type: '-',
          required: false,
          description: '首版不接收算法文件上传；任意代码执行能力不在承诺范围内'
        }
      ],
      responseFields: [
        { name: 'code', type: 'number', description: '501' },
        { name: 'message', type: 'string', description: 'not_implemented' },
        { name: 'data', type: 'null', description: '无算法注册结果' }
      ],
      codeExamples: [
        {
          language: 'HTTP',
          code: `POST ${API_BASE}/v1/algorithm/custom
Authorization: Bearer <JWT>

# 响应（HTTP 501）
{"code":501,"message":"not_implemented","request_id":"...","data":null,
 "details":{"feature":"algorithm/custom","note":"首版仅支持平台内置算法"}}`
        }
      ]
    }
  ];

  const handleMobileMenuToggle = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  const handleApiSelection = (apiId: string) => {
    setActiveApiId(apiId);
  };

  const handleCopyCode = async (code: string, button: HTMLButtonElement) => {
    try {
      await navigator.clipboard.writeText(code);
      button.classList.add(styles.copied);
      button.innerHTML = '<i class="fas fa-check mr-1"></i>已复制';
      
      setTimeout(() => {
        button.classList.remove(styles.copied);
        button.innerHTML = '<i class="fas fa-copy mr-1"></i>复制';
      }, 2000);
    } catch (err) {
      console.error('复制失败:', err);
    }
  };

  const getApiMethodClass = (method: string) => {
    switch (method) {
      case 'GET':
        return styles.apiMethodGet;
      case 'POST':
        return styles.apiMethodPost;
      case 'PUT':
        return styles.apiMethodPut;
      case 'DELETE':
        return styles.apiMethodDelete;
      default:
        return styles.apiMethodPost;
    }
  };

  const activeApi = apiDetails.find(api => api.id === activeApiId);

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
              <Link to="/api-doc" className="text-primary font-medium border-b-2 border-primary py-1">API文档</Link>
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
        <section className="bg-white border-b border-border-light py-6">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-3xl font-bold text-text-primary">API文档</h1>
                <nav className="mt-2">
                  <ol className="flex items-center space-x-2 text-sm text-text-secondary">
                    <li><Link to="/home" className="hover:text-primary">首页</Link></li>
                    <li><i className="fas fa-chevron-right text-xs"></i></li>
                    <li className="text-text-primary">API文档</li>
                  </ol>
                </nav>
              </div>
              <div className="flex items-center space-x-4">
                <Link to="/api-manage" className={`${styles.btnPrimary} text-white px-6 py-2 rounded-lg font-medium`}>
                  <i className="fas fa-key mr-2"></i>
                  申请API密钥
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* API概览 */}
        <section className="py-12 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-text-primary mb-4">API概览</h2>
              <p className="text-lg text-text-secondary max-w-3xl mx-auto">
                DeepGuardian 提供媒体真伪检测 API 服务。已实装五个模态：图像（/v1/detect/image、/v1/detect/batch）、深度伪造（/v1/detect/deepfake）、音频（/v1/detect/audio）、视频（/v1/detect/video）、文本（/v1/detect/text）。其中视频/音频/文本/深度伪造为基线算法、阈值未校准（calibrated=false），接口可用但不承诺准确率；自定义算法与 PDF 导出仍为 501。
              </p>
            </div>
            
            <div className="grid md:grid-cols-3 gap-8">
              <div className="bg-bg-secondary rounded-xl p-6 text-center">
                <div className="w-12 h-12 bg-primary/10 rounded-lg flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-bolt text-primary text-xl"></i>
                </div>
                <h3 className="font-semibold text-text-primary mb-2">快速响应</h3>
                <p className="text-sm text-text-secondary">平均响应时间&lt;1秒，支持高并发请求</p>
              </div>
              
              <div className="bg-bg-secondary rounded-xl p-6 text-center">
                <div className="w-12 h-12 bg-secondary/10 rounded-lg flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-shield-alt text-secondary text-xl"></i>
                </div>
                <h3 className="font-semibold text-text-primary mb-2">安全可靠</h3>
                <p className="text-sm text-text-secondary">HTTPS加密传输，数据隐私保护</p>
              </div>
              
              <div className="bg-bg-secondary rounded-xl p-6 text-center">
                <div className="w-12 h-12 bg-tertiary/10 rounded-lg flex items-center justify-center mx-auto mb-4">
                  <i className="fas fa-code-branch text-tertiary text-xl"></i>
                </div>
                <h3 className="font-semibold text-text-primary mb-2">多语言支持</h3>
                <p className="text-sm text-text-secondary">Python、Java、JavaScript等多种语言示例</p>
              </div>
            </div>
          </div>
        </section>

        {/* API接口列表和详情 */}
        <section className="py-12 bg-bg-primary">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="grid lg:grid-cols-4 gap-8">
              {/* API接口列表 */}
              <div className="lg:col-span-1">
                <div className="bg-white rounded-xl shadow-card p-6 sticky top-24">
                  <h3 className="text-lg font-semibold text-text-primary mb-4">API接口</h3>
                  <nav className="space-y-2">
                    {apiDetails.map((api) => (
                      <button
                        key={api.id}
                        onClick={() => handleApiSelection(api.id)}
                        className={`${styles.sidebarItem} w-full text-left px-4 py-3 rounded-lg ${activeApiId === api.id ? styles.active : ''}`}
                      >
                        <i className={`${getApiIcon(api.id)} mr-3`}></i>
                        {api.title}
                        {api.statusBadge && (
                          <span className="ml-2 text-xs text-warning">（{api.statusBadge}）</span>
                        )}
                      </button>
                    ))}
                  </nav>
                </div>
              </div>

              {/* API接口详情 */}
              <div className="lg:col-span-3">
                {activeApi && (
                  <div className="bg-white rounded-xl shadow-card p-8 mb-8">
                    <div className="flex items-center justify-between mb-6">
                      <div>
                        <h2 className="text-2xl font-bold text-text-primary">{activeApi.title}</h2>
                        <p className="text-text-secondary mt-1">{activeApi.description}</p>
                      </div>
                      <div className="flex items-center">
                        <span className={`${getApiMethodClass(activeApi.method)} px-4 py-2 rounded-lg text-sm font-medium`}>
                          {activeApi.method}
                        </span>
                        {activeApi.statusBadge && (
                          <span className="ml-2 px-3 py-2 rounded-lg text-sm font-medium bg-warning/10 text-warning">
                            {activeApi.statusBadge}
                          </span>
                        )}
                      </div>
                    </div>
                    
                    <div className="mb-6">
                      <h3 className="text-lg font-semibold text-text-primary mb-3">接口地址</h3>
                      <div className="bg-bg-secondary rounded-lg p-4">
                        <code className="text-primary font-mono">{activeApi.url}</code>
                      </div>
                    </div>

                    <div className="mb-6">
                      <h3 className="text-lg font-semibold text-text-primary mb-3">请求参数</h3>
                      <div className="overflow-x-auto">
                        <table className={`${styles.paramTable} w-full`}>
                          <thead>
                            <tr>
                              <th>参数名</th>
                              <th>类型</th>
                              <th>是否必填</th>
                              <th>描述</th>
                            </tr>
                          </thead>
                          <tbody>
                            {activeApi.requestParams.map((param, index) => (
                              <tr key={index}>
                                <td>{param.name}</td>
                                <td>{param.type}</td>
                                <td>{param.required ? '是' : '否'}</td>
                                <td>{param.description}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    {activeApi.responseFields && (
                      <div className="mb-6">
                        <h3 className="text-lg font-semibold text-text-primary mb-3">响应格式</h3>
                        <div className="overflow-x-auto">
                          <table className={`${styles.paramTable} w-full`}>
                            <thead>
                              <tr>
                                <th>字段名</th>
                                <th>类型</th>
                                <th>描述</th>
                              </tr>
                            </thead>
                            <tbody>
                              {activeApi.responseFields.map((field, index) => (
                                <tr key={index}>
                                  <td>{field.name}</td>
                                  <td>{field.type}</td>
                                  <td>{field.description}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}

                    {activeApi.codeExamples && (
                      <div className="mb-6">
                        <h3 className="text-lg font-semibold text-text-primary mb-3">调用示例</h3>
                        <div className="space-y-4">
                          {activeApi.codeExamples.map((example, index) => (
                            <div key={index}>
                              <h4 className="font-medium text-text-primary mb-2">{example.language}</h4>
                              <div className="relative">
                                <button 
                                  className={styles.copyButton}
                                  onClick={(e) => handleCopyCode(example.code, e.currentTarget)}
                                >
                                  <i className="fas fa-copy mr-1"></i>复制
                                </button>
                                <pre className={styles.codeBlock}>
                                  <code>{example.code}</code>
                                </pre>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        </section>

        {/* 常见问题 */}
        <section className="py-12 bg-white">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-text-primary mb-4">常见问题</h2>
              <p className="text-lg text-text-secondary">API集成过程中可能遇到的问题及解决方案</p>
            </div>
            
            <div className="space-y-6">
              <div className="bg-bg-secondary rounded-xl p-6">
                <h3 className="font-semibold text-text-primary mb-3">如何获取API密钥？</h3>
                <p className="text-text-secondary">注册DeepGuardian账号后，在个人中心的API管理页面可以生成API密钥。企业用户可以联系客服获取更高权限的API密钥。</p>
              </div>
              
              <div className="bg-bg-secondary rounded-xl p-6">
                <h3 className="font-semibold text-text-primary mb-3">API调用有什么限制？</h3>
                <p className="text-text-secondary">调用配额由 API 密钥的 quota_month 决定（超限返回 429 quota_exceeded）。文件大小上限：图片 10MB、音频 50MB、视频 200MB；以接口返回为准。</p>
              </div>
              
              <div className="bg-bg-secondary rounded-xl p-6">
                <h3 className="font-semibold text-text-primary mb-3">如何处理API调用失败？</h3>
                <p className="text-text-secondary">API调用失败时会返回相应的错误码和错误信息。常见原因包括：API密钥无效、文件格式不支持、文件大小超限等。请根据错误信息进行排查。</p>
              </div>
              
              <div className="bg-bg-secondary rounded-xl p-6">
                <h3 className="font-semibold text-text-primary mb-3">是否支持HTTPS？</h3>
                <p className="text-text-secondary">是的，DeepGuardian所有API接口都支持HTTPS加密传输，确保数据传输的安全性。</p>
              </div>
              
              <div className="bg-bg-secondary rounded-xl p-6">
                <h3 className="font-semibold text-text-primary mb-3">如何查看API调用统计？</h3>
                <p className="text-text-secondary">在API管理后台可以查看详细的API调用统计，包括调用量、成功率、错误率等数据。</p>
              </div>
            </div>
            <p className="text-center text-sm text-text-secondary mt-8">
              体积上限（图片 10MB / 音频 50MB / 视频 200MB）与批量上限（50 个文件）为文档口径，
              实际以接口返回的错误码（413 image_too_large / payload_too_large、422 batch_too_large）为准。
            </p>
          </div>
        </section>
      </main>
    </div>
  );
};

const getApiIcon = (apiId: string): string => {
  const iconMap: { [key: string]: string } = {
    'image-detect': 'fas fa-image',
    'audio-detect': 'fas fa-microphone',
    'video-detect': 'fas fa-video',
    'text-detect': 'fas fa-file-alt',
    'batch-detect': 'fas fa-layer-group',
    'report-get': 'fas fa-download',
    'custom-algorithm': 'fas fa-cogs'
  };
  return iconMap[apiId] || 'fas fa-code';
};

export default ApiDocPage;

