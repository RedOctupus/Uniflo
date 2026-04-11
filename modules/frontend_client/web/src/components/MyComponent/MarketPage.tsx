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
  const [sortBy, setSortBy] = useState<'latest' | 'oldest'>('latest');
  const [selectedCategory, setSelectedCategory] = useState<string>('all');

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
      // Use standard alert/toast with a clear link or just informative text
      showToast(`安装成功！请前往“我的${marketTab === 'skill' ? '技能' : '应用'}”查看。`, "success");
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

  const categories = Array.from(new Set(items.filter(i => i.item_type === marketTab).map(i => i.category || 'default')));

  const filteredItems = items
    .filter(item => item.item_type === marketTab)
    .filter(item => selectedCategory === 'all' || (item.category || 'default') === selectedCategory)
    .filter(item => 
      item.name.toLowerCase().includes(query.toLowerCase()) || 
      (item.description && item.description.toLowerCase().includes(query.toLowerCase()))
    )
    .sort((a, b) => {
      const tA = new Date(a.published_at).getTime();
      const tB = new Date(b.published_at).getTime();
      return sortBy === 'latest' ? tB - tA : tA - tB;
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
              onClick={() => { setMarketTab('second_level_skill'); setSelectedCategory('all'); setQuery(''); }}
            >
              应用 (二级 Skill)
            </button>
            <button 
              className={`btn ${marketTab === 'skill' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => { setMarketTab('skill'); setSelectedCategory('all'); setQuery(''); }}
            >
              技能 (基础 Skill)
            </button>
          </div>

          <div className="market-filters" style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
            <input
              type="text"
              className="market-search"
              placeholder={marketTab === 'second_level_skill' ? '搜索应用名称或描述...' : '搜索技能名称或描述...'}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              style={{ padding: '8px 12px', border: '1px solid #e2e8f0', borderRadius: '8px', minWidth: '200px' }}
            />
            <select
              className="market-sort"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              style={{ padding: '8px 12px', border: '1px solid #e2e8f0', borderRadius: '8px', background: 'white' }}
            >
              <option value="all">所有分类</option>
              {categories.map(c => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
            <select
              className="market-sort"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as 'latest' | 'oldest')}
              style={{ padding: '8px 12px', border: '1px solid #e2e8f0', borderRadius: '8px', background: 'white' }}
            >
              <option value="latest">最新发布</option>
              <option value="oldest">最早发布</option>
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
              <div key={item.market_id} className="market-card" style={{ display: 'flex', flexDirection: 'column', height: '100%', border: '1px solid #e2e8f0', borderRadius: '16px', background: 'white', padding: '20px' }}>
                <div className="market-card-content" style={{ flex: 1 }}>
                  <div className="market-card-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
                    <h3 className="market-card-title" style={{ margin: 0, fontSize: '16px', fontWeight: 600 }}>{item.name}</h3>
                    <span className="market-category" style={{ fontSize: '12px', padding: '2px 8px', background: '#f1f5f9', borderRadius: '12px', color: '#475569' }}>
                      {item.category || 'default'}
                    </span>
                  </div>
                  <p className="market-card-desc" style={{ fontSize: '14px', color: '#64748b', marginBottom: '16px', display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                    {item.description || '无描述'}
                  </p>
                  
                  <div style={{ fontSize: '12px', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ color: '#94a3b8' }}>提供者:</span>
                    {item.publisher === 'system' || item.publisher === 'admin' ? (
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', color: '#059669', fontWeight: 500 }}>
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="9 12 11 14 15 10"/></svg>
                        官方认证
                      </span>
                    ) : (
                      <span style={{ color: '#475569' }}>{item.publisher || '社区'}</span>
                    )}
                  </div>

                  <div className="market-tags" style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginBottom: '16px' }}>
                    {(item.tags || []).map((t: string) => (
                      <span key={t} className="market-tag" style={{ fontSize: '11px', padding: '2px 6px', border: '1px solid #e2e8f0', borderRadius: '4px', color: '#64748b' }}>{t}</span>
                    ))}
                  </div>
                </div>
                
                <div className="market-card-footer" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '1px solid #f1f5f9', paddingTop: '16px' }}>
                  <div className="market-date" style={{ fontSize: '12px', color: '#94a3b8' }}>
                    {new Date(item.published_at).toLocaleDateString()}
                  </div>
                  <button
                    className={`btn ${item.installed ? 'btn-installed' : 'btn-primary'}`}
                    onClick={() => handleInstall(item.market_id)}
                    disabled={item.installed}
                    style={{ padding: '6px 12px', display: 'flex', alignItems: 'center', gap: '4px' }}
                  >
                    {item.installed && (
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M5 13l4 4L19 7" />
                      </svg>
                    )}
                    {item.installed ? '已安装' : '获取'}
                  </button>
                </div>
              </div>
            ))}
            {filteredItems.length === 0 && (
              <div className="empty-state" style={{ gridColumn: '1 / -1', textAlign: 'center', padding: '40px 0', color: '#64748b' }}>
                <p>没有找到匹配的应用或技能</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
