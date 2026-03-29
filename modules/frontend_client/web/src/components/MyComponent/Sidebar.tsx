import "./Sidebar.css";

const menuItems = ["市场", "对话", "工作流与 Skills", "后台运行", "轨迹与审计", "设置"];

interface Props {
  activeTab: string;
  onTabChange: (tab: string) => void;
  agentReady: boolean;
}

export default function Sidebar({ activeTab, onTabChange, agentReady }: Props) {
  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div className="sidebar-title">UNIFLO</div>
        <div className="sidebar-subtitle">
          对话驱动的工作流与 Skills 平台，支持能力复用、动态生成、长期运行与可追溯审计。
        </div>
      </div>

      <div className="sidebar-menu">
        {menuItems.map((item) => (
          <button
            key={item}
            className={`menu-item ${activeTab === item ? "active" : ""}`}
            type="button"
            onClick={() => onTabChange(item)}
          >
            {item}
          </button>
        ))}
      </div>

      <div className="sidebar-footer">
        <div className="mode-tag">Chat Runtime：{agentReady ? "已就绪" : "未就绪"}</div>
      </div>
    </aside>
  );
}
