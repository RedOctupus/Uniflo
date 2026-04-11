import React, { useMemo } from 'react';
import './ResultTemplateRenderer.css';

interface Props {
    content: string;
    isTyping?: boolean;
    children: React.ReactNode;
}

export const ResultTemplateRenderer: React.FC<Props> = ({ content, isTyping, children }) => {
    const templateType = useMemo(() => {
        if (!content) return null;

        // Very lightweight detection based on keywords in the content
        const lowerContent = content.toLowerCase();

        if (
            (lowerContent.includes('天气') || lowerContent.includes('weather')) &&
            (lowerContent.includes('温度') || lowerContent.includes('temperature') || lowerContent.includes('晴') || lowerContent.includes('雨'))
        ) {
            return 'weather';
        }

        if (
            (lowerContent.includes('旅行') || lowerContent.includes('行程') || lowerContent.includes('travel') || lowerContent.includes('itinerary')) &&
            (lowerContent.includes('day 1') || lowerContent.includes('第一天') || lowerContent.includes('酒店') || lowerContent.includes('航班'))
        ) {
            return 'travel';
        }

        if (
            (lowerContent.includes('搜索结果') || lowerContent.includes('摘要') || lowerContent.includes('search results') || lowerContent.includes('summary')) &&
            (lowerContent.includes('参考') || lowerContent.includes('来源') || lowerContent.includes('source'))
        ) {
            return 'search';
        }

        return null;
    }, [content]);

    if (!templateType) {
        return <>{children}</>;
    }

    const getTemplateHeader = () => {
        switch (templateType) {
            case 'weather':
                return { icon: '🌤️', title: '天气预报' };
            case 'travel':
                return { icon: '✈️', title: '旅行方案' };
            case 'search':
                return { icon: '🔍', title: '搜索摘要' };
            default:
                return { icon: '📄', title: '结果' };
        }
    };

    const header = getTemplateHeader();

    return (
        <div className={`result-template-card template-${templateType}`}>
            <div className="result-template-header">
                <span className="template-icon">{header.icon}</span>
                <span className="template-title">{header.title}</span>
                {isTyping && <span className="template-typing-indicator">生成中...</span>}
            </div>
            <div className="result-template-body">
                {children}
            </div>
        </div>
    );
};
