import "./CapabilityInfo.css";

interface Props {
  capability: string;
  taskId: string;
  mode: string;
}

export default function CapabilityInfo({ capability, taskId, mode }: Props) {
  return (
    <div className="capability-info">
      <span className="cap-tag">能力：{capability}</span>
      <span className="task-id">{taskId}</span>
      <span className="mode">{mode}</span>
    </div>
  );
}
