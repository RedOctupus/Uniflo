import React from 'react';
import './CapabilityInfo.css';

interface Props {
  capability: string;
  taskId: string;
  mode: string;
}

const CapabilityInfo: React.FC<Props> = ({ capability, taskId, mode }) => {
  return (
    <div className="capability-info">
      <span className="cap-tag">能力：{capability}</span>
      <span className="task-id">{taskId}</span>
      <span className="mode">{mode}</span>
    </div>
  );
};

export default CapabilityInfo;