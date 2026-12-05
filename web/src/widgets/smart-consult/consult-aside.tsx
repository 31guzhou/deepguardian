import { Honesty } from '../../design/ui';

interface Props {
  onQuickQuestion: (question: string) => void;
  disabled?: boolean;
}

const QUICK = [
  '如何判断一张图片是否被AI生成？',
  '音频检测的准确率有多高？',
  '什么是深度伪造技术？',
  '如何防范AI换脸诈骗？',
];

export default function ConsultAside({ onQuickQuestion, disabled = false }: Props) {
  return (
    <aside>
      <div className="dg-label">这个助手能回答什么</div>
      <div className="mt-3 border-t" style={{ borderColor: 'var(--dg-line-2)' }}>
        {[
          ['检测口径', '判定三态、置信度、通道分数分别是什么意思'],
          ['模态边界', '图像 / 视频 / 音频 / 文本 / 深度伪造各自能做到哪一步'],
          ['材料处理', '本地化部署与“材料不出域”的具体含义'],
          ['防骗常识', 'AI 换脸、语音克隆、伪造票据的常见破绽'],
        ].map(([k, v]) => (
          <div key={k} className="border-b py-3" style={{ borderColor: 'var(--dg-line)' }}>
            <div className="text-[13px] font-medium">{k}</div>
            <p className="dg-small mt-1">{v}</p>
          </div>
        ))}
      </div>

      <div className="dg-label mt-8">可以这样问</div>
      <div className="mt-3 flex flex-col gap-2">
        {QUICK.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => onQuickQuestion(q)}
            disabled={disabled}
            className="border px-3 py-2 text-left text-[12.5px] transition-colors"
            style={{ borderColor: 'var(--dg-line)', borderRadius: 2, color: 'var(--dg-ink-2)' }}
          >
            {q}
          </button>
        ))}
      </div>

      <div className="mt-8">
        <Honesty>
          对话由大模型生成，可能出错或不完整；涉及真假判定一律以检测接口返回的结论与证据为准。
          阈值未完成生产标定（calibrated = false），回复中的精度表述不构成承诺。
        </Honesty>
      </div>

      <div className="mt-6 border-t pt-4" style={{ borderColor: 'var(--dg-line)' }}>
        <p className="dg-small">
          聊天记录保存在本浏览器 localStorage（键名 smart_consult_messages），点“清空记录”会同时删除本地缓存；
          对话内容会发送到大模型服务处理。
        </p>
      </div>
    </aside>
  );
}