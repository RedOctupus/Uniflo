import { render, screen, fireEvent } from '@testing-library/react';
import { MarkdownRenderer } from './MarkdownRenderer';
import { ActionToolbar } from './ActionToolbar';

describe('MarkdownRenderer Component', () => {
  it('应当正确渲染 Markdown 标题和列表', () => {
    const md = '# 标题\n- 列表项1';
    render(<MarkdownRenderer content={md} />);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('标题');
    expect(screen.getByRole('listitem')).toHaveTextContent('列表项1');
  });

  it('应当防御 XSS 攻击 (rehype-sanitize)', () => {
    const maliciousMd = 'Hello <script>alert("xss")</script> [click](javascript:alert("xss"))';
    render(<MarkdownRenderer content={maliciousMd} />);
    // script 标签应当被移除或转义
    expect(screen.queryByText('alert("xss")')).not.toBeInTheDocument();
    // 非法协议链接应当被过滤
    expect(screen.getByRole('link')).not.toHaveAttribute('href', 'javascript:alert("xss")');
  });

  it('应当对敏感词进行脱敏处理', () => {
    const content = '这是我的 apikey=12345abcd';
    render(<MarkdownRenderer content={content} />);
    expect(screen.getByText(/apikey=\*\*\*HIDDEN\*\*\*/)).toBeInTheDocument();
    expect(screen.queryByText('12345abcd')).not.toBeInTheDocument();
  });
});

describe('ActionToolbar Component', () => {
  it('应当渲染一键复制、朗读和导出按钮', () => {
    render(<ActionToolbar content="测试内容" messageId="123" />);
    expect(screen.getByTitle('一键复制')).toBeInTheDocument();
    expect(screen.getByTitle('语音朗读')).toBeInTheDocument();
    expect(screen.getByTitle('导出 PDF')).toBeInTheDocument();
  });
});