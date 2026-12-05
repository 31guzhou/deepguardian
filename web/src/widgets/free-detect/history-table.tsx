import { Link } from 'react-router-dom';
import { Icon, type IconName } from '../../shared/ui/icon';
import type { RecentTask } from './types';

interface HistoryTableProps {
  tasks: RecentTask[];
  error: string;
}

const contentTypeLabel = (ct: string): string =>
  ({ image: '图片', deepfake: '深度伪造', audio: '音频', video: '视频', text: '文本' } as Record<string, string>)[ct] ||
  ct ||
  '未知';
const contentTypeIcon = (ct: string): IconName =>
  ({ image: 'image', deepfake: 'user-shield', audio: 'microphone', video: 'video', text: 'text' } as Record<string, IconName>)[ct] ||
  'file';

/** 检测历史（数据来自 GET /v1/tasks，加载与错误文案由页面给出）。 */
export default function HistoryTable({ tasks, error }: HistoryTableProps) {
  return (
    <div className="mt-8">
      <div className="dg-card  p-8">
        <div className="flex items-center justify-between mb-6">
          <h3 className="text-xl font-bold text-[#14181d]">检测历史</h3>
          <Link to="/user-center" className="text-[#14181d] text-[#14181d]:text-[#14181d]/80 text-sm font-medium">
            查看全部 </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-[#ddd8d0]">
                <th className="text-left py-3 px-4 font-medium text-[#6d757e]">内容类型</th>
                <th className="text-left py-3 px-4 font-medium text-[#6d757e]">提交时间</th>
                <th className="text-left py-3 px-4 font-medium text-[#6d757e]">检测结果</th>
                <th className="text-left py-3 px-4 font-medium text-[#6d757e]">操作</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr key={task.id} className="border-b border-[#ddd8d0] text-[#14181d]:bg-[#ece8e1]/50 transition-colors">
                  <td className="py-3 px-4">
                    <div className="flex items-center space-x-2">
                      <Icon name={contentTypeIcon(task.contentType)} className="text-[#14181d]" />
                      <span>{contentTypeLabel(task.contentType)}</span>
                    </div>
                  </td>
                  <td className="py-3 px-4 text-[#6d757e]">{task.submitTime || '—'}</td>
                  <td className="py-3 px-4">
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                        task.status === 'done'
                          ? 'bg-[#1d6152]/10 text-[#1d6152]'
                          : task.status === 'failed'
                            ? 'bg-[#ad3529]/10 text-[#ad3529]'
                            : 'bg-[#ece8e1] text-[#6d757e]'
                      }`}
                    >
                      {task.status === 'done'
                        ? '已完成'
                        : task.status === 'failed'
                          ? `失败（${task.errorCode || 'error'}）`
                          : '处理中'}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    {task.reportId ? (
                      <Link
                        to={`/report-detail?report_id=${task.reportId}`}
                        className="text-[#14181d] text-[#14181d]:text-[#14181d]/80 text-sm font-medium"
                      >
                        查看报告
                      </Link>
                    ) : (
                      <span className="text-sm text-[#6d757e]">—</span>
                    )}
                  </td>
                </tr>
              ))}
              {tasks.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-8 text-center text-[#6d757e]">
                    {error || '暂无检测记录（登录后检测会写入 /v1/tasks）'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}