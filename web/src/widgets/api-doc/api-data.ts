import { API_BASE } from '../../services/api';
import type { ApiDetail } from './types';

export const API_DETAILS: ApiDetail[] = [
  {
    id: 'image-detect',
    title: '图片检测 API',
    description: '检测图片是否为 AI 生成、PS 篡改或合成内容；单请求返回判定、置信度、证据与依据。',
    method: 'POST',
    url: `${API_BASE}/v1/detect/image`,
    requestParams: [
      { name: 'file', type: 'file', required: true, description: '待检测图片（multipart 字段名 file），支持 JPG/PNG/WEBP，最大 10MB' },
      { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket，默认 free' },
      { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单' },
      { name: 'detect_types', type: 'array', required: false, description: '检测类型，可选值：ai_generated, photoshop, splicing' },
    ],
    responseFields: [
      { name: 'task_id', type: 'string', description: '检测任务 ID（已落库）' },
      { name: 'result', type: 'string', description: '检测结果：real / fake / suspicious' },
      { name: 'confidence', type: 'number', description: '置信度，0–100' },
      { name: 'analysis', type: 'object', description: '详细分析结果' },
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

print(result)`,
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
});`,
      },
    ],
  },
  {
    id: 'audio-detect',
    title: '音频检测 API',
    description: '检测 WAV 中的复制段与拼接突变（基线规则，阈值未校准）；仅接受 WAV PCM。',
    method: 'POST',
    url: `${API_BASE}/v1/detect/audio`,
    requestParams: [
      { name: 'file', type: 'file', required: true, description: '待检测音频（multipart 字段名 file）；仅 WAV PCM，最大 50MB（无 ffmpeg，MP3 请先转 WAV）' },
      { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单' },
    ],
  },
  {
    id: 'video-detect',
    title: '视频检测 API',
    description: '按 1fps 最多抽 6 帧复用图像通道（基线，抽样参数未标定）。',
    method: 'POST',
    url: `${API_BASE}/v1/detect/video`,
    requestParams: [
      { name: 'file', type: 'file', required: true, description: '待检测视频（multipart 字段名 file），MP4/AVI/MOV 等，最大 200MB' },
      { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket' },
      { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送，不放在表单' },
    ],
  },
  {
    id: 'text-detect',
    title: '文本检测 API',
    description: '检测复制粘贴型重复段落（字符 n-gram；基线，阈值未校准）。',
    method: 'POST',
    url: `${API_BASE}/v1/detect/text`,
    requestParams: [
      { name: 'text', type: 'string', required: true, description: '待检测文本内容（JSON body），最大 10000 字符，超限返回 400' },
      { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket' },
      { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
    ],
  },
  {
    id: 'deepfake-detect',
    title: '深度伪造检测 API',
    description: '肤色人脸候选 + 高通残差 / 块效应 / 色度高频取证（基线启发式，不是 deepfake 模型）。',
    method: 'POST',
    url: `${API_BASE}/v1/detect/deepfake`,
    requestParams: [
      { name: 'file', type: 'file', required: true, description: '含人脸的图片（multipart 字段名 file），最大 10MB；未检出人脸时返回 undetermined' },
      { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
    ],
    responseFields: [
      { name: 'task_id', type: 'string', description: '检测任务 ID（已落库）' },
      { name: 'verdict', type: 'string', description: 'real / fake / suspicious / undetermined' },
      { name: 'report_id', type: 'string', description: '报告 ID（GET /v1/report/{id}）' },
      { name: 'evidence.boxes', type: 'array', description: '人脸候选框（归一化 0–1）' },
    ],
  },
  {
    id: 'batch-detect',
    title: '批量检测 API',
    description: '批量提交多个文件，返回 202 与 batch_id / task_ids；单次最多 50 个文件。',
    method: 'POST',
    url: `${API_BASE}/v1/detect/batch`,
    requestParams: [
      { name: 'files', type: 'array', required: true, description: '待检测文件数组（multipart 字段名 files，可重复追加），支持混合类型，单次最多 50 个' },
      { name: 'scene', type: 'string', required: false, description: '场景：free / judicial / financial / ticket' },
      { name: 'callback_url', type: 'string', required: false, description: '检测完成后的回调地址' },
      { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
    ],
    responseFields: [
      { name: 'batch_id', type: 'string', description: '批次号' },
      { name: 'task_ids', type: 'array', description: '该批次下的任务 ID 列表' },
      { name: 'count', type: 'number', description: '本批文件数' },
      { name: 'items', type: 'array', description: '逐文件 task_id / filename / file_bytes / sha256' },
    ],
  },
  {
    id: 'report-get',
    title: '报告获取 API',
    description: '获取检测报告与存证链；JSON 与 HTML 已实现，PDF 导出未实现。',
    method: 'GET',
    url: `${API_BASE}/v1/report/{report_id}`,
    requestParams: [
      { name: 'report_id', type: 'string', required: true, description: '报告 ID，在 URL 路径中（GET /v1/report/{report_id}）' },
      { name: 'format', type: 'string', required: false, description: '报告格式：json（默认）/ html；pdf 返回 501' },
      { name: 'api_key', type: 'string', required: true, description: '以请求头 X-Api-Key（或 Authorization: Bearer）发送' },
    ],
    responseFields: [
      { name: 'report_id', type: 'string', description: '报告 ID' },
      { name: 'verdict', type: 'string', description: 'real / fake / suspicious / undetermined' },
      { name: 'confidence', type: 'number', description: '置信度' },
      { name: 'report_sha256', type: 'string', description: '报告哈希' },
      { name: 'chain_json', type: 'array', description: '存证链步骤（时间 / 哈希 / 版本 / 设备）' },
      { name: 'report', type: 'object', description: '检测 data 段（metrics / evidence / rationale）' },
    ],
  },
  {
    id: 'custom-algorithm',
    title: '自定义算法 API',
    description: '未实现 · 501：后端返回 not_implemented。首版仅支持平台内置算法，不接收 .py 上传。',
    method: 'POST',
    url: `${API_BASE}/v1/algorithm/custom`,
    statusBadge: '未实现 · 501',
    requestParams: [
      { name: '（无）', type: '-', required: false, description: '首版不接收算法文件上传；任意代码执行能力不在承诺范围内' },
    ],
    responseFields: [
      { name: 'code', type: 'number', description: '501' },
      { name: 'message', type: 'string', description: 'not_implemented' },
      { name: 'data', type: 'null', description: '无算法注册结果' },
    ],
    codeExamples: [
      {
        language: 'HTTP',
        code: `POST ${API_BASE}/v1/algorithm/custom
Authorization: Bearer <JWT>

# 响应（HTTP 501）
{"code":501,"message":"not_implemented","request_id":"...","data":null,
 "details":{"feature":"algorithm/custom","note":"首版仅支持平台内置算法"}}`,
      },
    ],
  },
];