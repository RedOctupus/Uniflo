import React, { useMemo } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeSanitize from 'rehype-sanitize';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';

interface MarkdownProps {
  content: string;
}

export const MarkdownRenderer: React.FC<MarkdownProps> = React.memo(({ content }) => {
  // 敏感词脱敏处理 (示例)
  const safeContent = useMemo(() => {
    return content.replace(/apikey=[\w-]+/gi, 'apikey=***HIDDEN***');
  }, [content]);

  return (
    <div className="uniflo-markdown-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeSanitize]}
        components={{
          code({ node, inline, className, children, ...props }: any) {
            const match = /language-(\w+)/.exec(className || '');
            const codeString = String(children).replace(/\n$/, '');
            
            return !inline && match ? (
              <div className="code-block-wrapper">
                <div className="code-block-header">
                  <span className="lang-label">{match[1]}</span>
                  <button 
                    className="copy-btn"
                    onClick={() => navigator.clipboard.writeText(codeString)}
                  >
                    复制
                  </button>
                </div>
                <SyntaxHighlighter
                  style={vscDarkPlus as any}
                  language={match[1]}
                  PreTag="div"
                  {...props}
                >
                  {codeString}
                </SyntaxHighlighter>
              </div>
            ) : (
              <code className="inline-code" {...props}>
                {children}
              </code>
            );
          },
          img({ node, src, alt, ...props }: any) {
            return (
              <img
                src={src}
                alt={alt || 'AI生成的配图'}
                loading="lazy"
                decoding="async"
                className="lazy-image"
                {...props}
              />
            );
          },
          table({ children }: any) {
            return <div className="table-responsive"><table>{children}</table></div>;
          }
        }}
      >
        {safeContent}
      </ReactMarkdown>
    </div>
  );
});
