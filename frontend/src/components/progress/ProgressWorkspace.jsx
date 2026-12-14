import ActivityLog from "./ActivityLog.jsx";
import ElapsedTimer from "./ElapsedTimer.jsx";
import SkeletonReport from "./SkeletonReport.jsx";

export default function ProgressWorkspace({ events, status, reconnecting }) {
  return (
    <div className="progress-workspace">
      <h1 className="sr-only">Building your market brief</h1>
      <div className="progress-workspace__main">
        <ElapsedTimer events={events} status={status} />
        <ActivityLog events={events} status={status} reconnecting={reconnecting} />
      </div>
      <SkeletonReport />
    </div>
  );
}
