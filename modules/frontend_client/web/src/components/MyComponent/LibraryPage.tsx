import { useState } from "react";
import MyAppPage from "./MyAppPage";
import MySkillPage from "./MySkillPage";
import "./LibraryPage.css";

export default function LibraryPage() {
  const [activeSubTab, setActiveSubTab] = useState<"app" | "skill">("app");

  return (
    <div className="page-container">
      <div className="page-header">
        <h2>我的应用与技能</h2>
        <p>管理您自己创建和从市场安装的应用与技能。</p>
      </div>

      <div className="page-content">
        <div className="library-tabs">
          <button 
            className={`btn ${activeSubTab === "app" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setActiveSubTab("app")}
          >
            我的应用
          </button>
          <button 
            className={`btn ${activeSubTab === "skill" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setActiveSubTab("skill")}
          >
            我的技能
          </button>
        </div>
        <div className="library-content">
          {activeSubTab === "app" ? <MyAppPage /> : <MySkillPage />}
        </div>
      </div>
    </div>
  );
}
