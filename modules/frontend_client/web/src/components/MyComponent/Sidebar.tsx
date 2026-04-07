import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import "./Sidebar.css";

const menuItems = [
  { label: "市场", path: "/market" },
  { label: "对话", path: "/dialog" },
  { label: "我的应用与技能", path: "/library" },
  { label: "后台运行", path: "/backend-run" },
  { label: "轨迹与审计", path: "/tracking" },
  { label: "配置", path: "/settings" },
];

export default function Sidebar() {
  const location = useLocation();
  const navigate = useNavigate();
  const [isOpen, setIsOpen] = useState(false);

  const toggleSidebar = () => setIsOpen(!isOpen);

  const handleNav = (path: string) => {
    navigate(path);
    setIsOpen(false);
  };

  return (
    <>
      <div className="mobile-header">
        <div className="mobile-title">OpenUniflo</div>
        <button className="mobile-menu-btn" onClick={toggleSidebar}>
          ☰
        </button>
      </div>
      
      {isOpen && <div className="sidebar-overlay" onClick={() => setIsOpen(false)} />}
      
      <aside className={`sidebar ${isOpen ? "open" : ""}`}>
        <div className="sidebar-header">
          <div className="sidebar-title">OpenUniflo</div>
          <div className="sidebar-subtitle">
            对话驱动的应用与技能平台，支持能力复用、动态生成、长期运行与可追溯审计。
          </div>
        </div>

        <div className="sidebar-menu">
          {menuItems.map((item) => (
            <button
              key={item.label}
              className={`menu-item ${location.pathname.startsWith(item.path) ? "active" : ""}`}
              type="button"
              onClick={() => handleNav(item.path)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="sidebar-footer">
          <div className="mode-tag">Phase 5 (Refactored)</div>
        </div>
      </aside>
    </>
  );
}
