import React, { useState } from 'react';
import html2pdf from 'html2pdf.js';

interface ActionToolbarProps {
  content: string;
  messageId: string;
}

export const ActionToolbar: React.FC<ActionToolbarProps> = ({ content, messageId }) => {
  const [speaking, setSpeaking] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(content).then(() => {
      // Optional: show a small toast or change icon
      alert("复制成功！");
    });
  };

  const handleSpeak = () => {
    if (!('speechSynthesis' in window)) {
      alert("当前浏览器不支持语音朗读");
      return;
    }
    
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }

    const utterance = new SpeechSynthesisUtterance(content);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    
    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  const handleExportPDF = () => {
    const element = document.getElementById(`msg-${messageId}`);
    if (!element) return;
    
    const opt = {
      margin:       10,
      filename:     `对话导出-${messageId}.pdf`,
      image:        { type: 'jpeg' as const, quality: 0.98 },
      html2canvas:  { scale: 2 },
      jsPDF:        { unit: 'mm' as const, format: 'a4', orientation: 'portrait' as const }
    };
    
    // Temporarily hide the toolbar during export
    const toolbar = element.querySelector('.action-toolbar') as HTMLElement;
    if (toolbar) toolbar.style.display = 'none';
    
    html2pdf().set(opt).from(element).save().then(() => {
      if (toolbar) toolbar.style.display = 'flex';
    });
  };

  return (
    <div className="action-toolbar">
      <button className="toolbar-btn" onClick={handleCopy} title="一键复制">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
      </button>
      <button className={`toolbar-btn ${speaking ? 'active' : ''}`} onClick={handleSpeak} title="语音朗读">
        {speaking ? (
           <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="4" y="4" width="16" height="16" rx="2" ry="2"></rect><rect x="9" y="9" width="6" height="6"></rect></svg>
        ) : (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>
        )}
      </button>
      <button className="toolbar-btn" onClick={handleExportPDF} title="导出 PDF">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>
      </button>
    </div>
  );
};
