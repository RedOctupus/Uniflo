import { useEffect, useState } from "react";
import { listMarketItems, installMarketItem, type MarketItem } from "../../services/api";
import { useFeedback } from "./FeedbackContext";
import "./MarketPage.css";

export default function MarketPage() {
  const [items, setItems] = useState<MarketItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const { showToast } = useFeedback();
  
  const [marketTab, setMarketTab] = useState<'second_level_skill' | 'skill'>('second_level_skill');
  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState<'latest'>('latest');

  async function fetchItems() {
    setLoading(true);
    try {
      const data = await listMarketItems();
      setItems(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void fetchItems();
  }, []);

  async function handleInstall(marketId: string) {
    try {
      await installMarketItem(marketId);
      showToast("安装成功", "success");
      void fetchItems();
    } catch (err: any) {
      const errMsg = err.message || String(err);
      if (errMsg.includes("409") || (err.details && err.details.detail && err.details.detail.includes("already installed"))) {
        showToast("您已安装过该条目，无法重复安装。", "info");
      } else {
        showToast("安装失败: " + errMsg, "error");
      }
    }
  }

  const filteredItems = items
    .filter(item => item.item_type === marketTab)
    .filter(item => item.name.toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) => {
      return new Date(b.published_at).getTime() - new Date(a.published_at).getTime();
    });

  return (
    <div className="page-container">
      <div className="page-header">
        <h2>市场</h2>
        <p>探索并安装由社区提供的优质应用和技能，扩展您的智能体能力。</p>
      </div>

      <div className="page-content">
        <div className="market-controls">
          <div className="market-tabs">
            <button 
              className={`btn ${marketTab === 'second_level_skill' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setMarketTab('second_level_skill')}
            >
              应用 (二级 Skill)
            </button>
            <button 
              className={`btn ${marketTab === 'skill' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setMarketTab('skill')}
            >
              技能 (基础 Skill)
            </button>
          </div>

          <div className="market-filters">
            <input
              type="text"
              className="market-search"
              placeholder={marketTab === 'second_level_skill' ? '搜索应用名称...' : '搜索技能名称...'}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <select
              className="market-sort"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'latest')}
            >
              <option value="latest">最新发布</option>
            </select>
          </div>
        </div>

        {error && <div className="market-error">{error}</div>}
        
        {loading ? (
          <div className="empty-state">
            <p>加载中...</p>
          </div>
        ) : (
          <div className="market-grid">
            {filteredItems.map(item => (
              <div key={item.market_id} className="market-card">
                <div className="market-card-content">
                  <div className="market-card-header">
                    <h3 className="market-card-title">{item.name}</h3>
                    <span className="market-category">
                      {item.category || 'default'}
                    </span>
                  </div>
                  <p className="market-card-desc">
                    {item.description || '无描述'}
                  </p>
                  <div className="market-tags">
                    {(item.tags || []).map((t: string) => (
                      <span key={t} className="market-tag">{t}</span>
                    ))}
                  </div>
                </div>
                
                <div className="market-card-footer">
                  <div className="market-date">
                    {new Date(item.published_at).toLocaleDateString()}
                  </div>
                  <button
                    className={`btn ${item.installed ? 'btn-installed' : 'btn-primary'}`}
                    onClick={() => handleInstall(item.market_id)}
                    disabled={item.installed}
                  >
                    {item.installed && (
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M5 13l4 4L19 7" />
                      </svg>
                    )}
                    {item.installed ? '已安装' : '保存到我的'}
                  </button>
                </div>
              </div>
            ))}
            {filteredItems.length === 0 && (
              <div className="empty-state" style={{ gridColumn: '1 / -1' }}>
                <p>没有找到匹配的应用或技能</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
