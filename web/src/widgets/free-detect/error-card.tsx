interface DetectErrorCardProps {
  message: string;
}

/** 检测失败：只显示错误卡片，不显示真假结论。 */
export default function DetectErrorCard({ message }: DetectErrorCardProps) {
  return (
    <div className="mt-6 bg-[#f8ebe8] border border-[#e6ccc6] rounded-[2px] p-6">
      <h3 className="font-semibold text-[#ad3529] mb-2">
        检测未完成
      </h3>
      <p className="text-sm text-[#6d757e]">{message}</p>
    </div>
  );
}