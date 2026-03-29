import "./ChatBubble.css";

interface Props {
  isUser: boolean;
  content: string;
}

export default function ChatBubble({ isUser, content }: Props) {
  return <div className={`chat-bubble ${isUser ? "user" : "ai"}`}>{content}</div>;
}
